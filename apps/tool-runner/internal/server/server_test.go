package server

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"sync"
	"testing"
	"time"

	"github.com/enterpriseops-ai/tool-runner/internal/audit"
	"github.com/enterpriseops-ai/tool-runner/internal/auth"
	"github.com/enterpriseops-ai/tool-runner/internal/config"
	"github.com/enterpriseops-ai/tool-runner/internal/tools"
	"github.com/enterpriseops-ai/tool-runner/internal/tools/k8s"
	appsv1 "k8s.io/api/apps/v1"
	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/client-go/kubernetes"
	"k8s.io/client-go/rest"
)

func newFakeK8sAPIServer(t *testing.T) *httptest.Server {
	t.Helper()
	var mu sync.Mutex
	replicas := int32(2)
	dep := &appsv1.Deployment{
		TypeMeta:   metav1.TypeMeta{APIVersion: "apps/v1", Kind: "Deployment"},
		ObjectMeta: metav1.ObjectMeta{Name: "payment", Namespace: "ops-lab"},
		Spec: appsv1.DeploymentSpec{
			Replicas: &replicas,
			Template: corev1.PodTemplateSpec{
				Spec: corev1.PodSpec{
					Containers: []corev1.Container{{Name: "app", Image: "nginx:1.25"}},
				},
			},
		},
		Status: appsv1.DeploymentStatus{
			Replicas:            2,
			ReadyReplicas:       2,
			UpdatedReplicas:     2,
			AvailableReplicas:   2,
			UnavailableReplicas: 0,
		},
	}

	return httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		w.Header().Set("Content-Type", "application/json")
		if r.Method == http.MethodPatch {
			var patch map[string]any
			_ = json.NewDecoder(r.Body).Decode(&patch)
			if spec, ok := patch["spec"].(map[string]any); ok {
				if rep, ok := spec["replicas"].(float64); ok {
					v := int32(rep)
					dep.Spec.Replicas = &v
					dep.Status.Replicas = v
					dep.Status.ReadyReplicas = v
					dep.Status.UpdatedReplicas = v
					dep.Status.AvailableReplicas = v
				}
			}
		}
		_ = json.NewEncoder(w).Encode(dep)
	}))
}

func newTestServer(t *testing.T) (*Server, *auth.MemoryTicketStore) {
	t.Helper()
	apiSrv := newFakeK8sAPIServer(t)
	t.Cleanup(apiSrv.Close)

	cs, err := kubernetes.NewForConfig(&rest.Config{Host: apiSrv.URL})
	if err != nil {
		t.Fatalf("new clientset: %v", err)
	}
	kc := &k8s.Client{
		Clientset:        cs,
		DefaultNamespace: "ops-lab",
		WritePolicy: k8s.WritePolicy{
			MinReplicas:   1,
			MaxReplicas:   5,
			VerifyTimeout: 2 * time.Second,
			PollInterval:  10 * time.Millisecond,
		},
	}
	reg := tools.NewRegistry()
	reg.Register(tools.Meta{Name: "k8s.restart_deployment", RiskLevel: tools.RiskHigh}, kc.RestartDeployment)
	reg.Register(tools.Meta{Name: "k8s.scale_deployment", RiskLevel: tools.RiskHigh}, kc.ScaleDeployment)

	store := auth.NewMemoryTicketStore()
	cfg := config.Config{
		SharedToken:    "test-token",
		DefaultNS:      "ops-lab",
		RequestTimeout: 5 * time.Second,
	}
	srv := NewWithDeps(
		cfg,
		reg,
		auth.NewAuthorizer(store, []string{"ops-lab"}),
		NewConcurrencyLimiter(100, 100, 10),
		audit.NewLogger("", 50),
	)
	return srv, store
}

func doInvoke(t *testing.T, h http.Handler, body map[string]any) *httptest.ResponseRecorder {
	t.Helper()
	b, _ := json.Marshal(body)
	req := httptest.NewRequest(http.MethodPost, "/v1/tools/invoke", bytes.NewReader(b))
	req.Header.Set("X-Tool-Token", "test-token")
	req.Header.Set("Content-Type", "application/json")
	w := httptest.NewRecorder()
	h.ServeHTTP(w, req)
	return w
}

func TestWriteToolRequiresValidOneTimeTicket(t *testing.T) {
	srv, store := newTestServer(t)
	h := srv.Handler()

	args := map[string]any{"namespace": "ops-lab", "name": "payment"}

	// 1. Missing ticket -> 403
	w := doInvoke(t, h, map[string]any{"tool": "k8s.restart_deployment", "args": args})
	if w.Code != http.StatusForbidden {
		t.Fatalf("expected 403 without ticket, got %d: %s", w.Code, w.Body.String())
	}

	// 2. Valid ticket -> 200 + verified + audit recorded
	hash, _ := auth.CanonicalArgsSHA256("k8s.restart_deployment", args)
	store.Put("ticket-ok", auth.TicketPayload{
		ApprovalID: "appr_100",
		Tool:       "k8s.restart_deployment",
		Namespace:  "ops-lab",
		ArgsSHA256: hash,
		Approver:   "alice",
		ExpiresAt:  time.Now().Add(5 * time.Minute).Unix(),
	})
	w = doInvoke(t, h, map[string]any{
		"tool":            "k8s.restart_deployment",
		"args":            args,
		"approval_ticket": "ticket-ok",
		"trace_id":        "trace_1",
	})
	if w.Code != http.StatusOK {
		t.Fatalf("expected 200 with valid ticket, got %d: %s", w.Code, w.Body.String())
	}
	var resp map[string]any
	_ = json.Unmarshal(w.Body.Bytes(), &resp)
	data := resp["data"].(map[string]any)
	if data["verified"] != true {
		t.Fatalf("expected verified=true, got %v", data["verified"])
	}

	// 3. Replaying same ticket -> 403
	w = doInvoke(t, h, map[string]any{
		"tool":            "k8s.restart_deployment",
		"args":            args,
		"approval_ticket": "ticket-ok",
	})
	if w.Code != http.StatusForbidden {
		t.Fatalf("expected 403 on replay, got %d", w.Code)
	}

	// 4. Audit endpoint has entries
	entries := srv.audit.Recent(10)
	if len(entries) < 3 {
		t.Fatalf("expected >= 3 audit entries, got %d", len(entries))
	}
}

func TestScaleGuardrailAndValidScale(t *testing.T) {
	srv, store := newTestServer(t)
	h := srv.Handler()

	// Out-of-range replicas -> 400
	badArgs := map[string]any{"namespace": "ops-lab", "name": "payment", "replicas": 99}
	badHash, _ := auth.CanonicalArgsSHA256("k8s.scale_deployment", badArgs)
	store.Put("ticket-scale-bad", auth.TicketPayload{
		ApprovalID: "appr_101",
		Tool:       "k8s.scale_deployment",
		Namespace:  "ops-lab",
		ArgsSHA256: badHash,
		Approver:   "alice",
		ExpiresAt:  time.Now().Add(5 * time.Minute).Unix(),
	})
	w := doInvoke(t, h, map[string]any{
		"tool":            "k8s.scale_deployment",
		"args":            badArgs,
		"approval_ticket": "ticket-scale-bad",
	})
	if w.Code != http.StatusBadRequest {
		t.Fatalf("expected 400 for replicas out of guardrail range, got %d: %s", w.Code, w.Body.String())
	}

	// In-range replicas -> 200 + verified
	goodArgs := map[string]any{"namespace": "ops-lab", "name": "payment", "replicas": 4}
	goodHash, _ := auth.CanonicalArgsSHA256("k8s.scale_deployment", goodArgs)
	store.Put("ticket-scale-ok", auth.TicketPayload{
		ApprovalID: "appr_102",
		Tool:       "k8s.scale_deployment",
		Namespace:  "ops-lab",
		ArgsSHA256: goodHash,
		Approver:   "alice",
		ExpiresAt:  time.Now().Add(5 * time.Minute).Unix(),
	})
	w = doInvoke(t, h, map[string]any{
		"tool":            "k8s.scale_deployment",
		"args":            goodArgs,
		"approval_ticket": "ticket-scale-ok",
	})
	if w.Code != http.StatusOK {
		t.Fatalf("expected 200 for valid scale, got %d: %s", w.Code, w.Body.String())
	}
}
