package k8s

import (
	"context"
	"encoding/json"
	"fmt"
	"time"

	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/types"
)

// WritePolicy holds guardrails for controlled Kubernetes write operations.
type WritePolicy struct {
	MinReplicas   int32
	MaxReplicas   int32
	VerifyTimeout time.Duration
	PollInterval  time.Duration
}

func (c *Client) policy() WritePolicy {
	p := c.WritePolicy
	if p.MinReplicas <= 0 {
		p.MinReplicas = 1
	}
	if p.MaxReplicas <= 0 {
		p.MaxReplicas = 10
	}
	if p.VerifyTimeout <= 0 {
		p.VerifyTimeout = 45 * time.Second
	}
	if p.PollInterval <= 0 {
		p.PollInterval = 2 * time.Second
	}
	return p
}

// RestartDeployment triggers a rolling restart by patching the restartedAt pod template annotation,
// then polls Deployment ReadyReplicas to verify the rollout took effect.
func (c *Client) RestartDeployment(ctx context.Context, args map[string]any) (any, error) {
	ns := strArg(args, "namespace", c.DefaultNamespace)
	name := strArg(args, "name", strArg(args, "workload", ""))
	if name == "" {
		return nil, fmt.Errorf("args.name (deployment) is required")
	}

	dep, err := c.Clientset.AppsV1().Deployments(ns).Get(ctx, name, metav1.GetOptions{})
	if err != nil {
		return nil, err
	}
	desired := int32(1)
	if dep.Spec.Replicas != nil {
		desired = *dep.Spec.Replicas
	}
	before := map[string]any{
		"replicas":       desired,
		"ready_replicas": dep.Status.ReadyReplicas,
		"generation":     dep.Generation,
	}

	restartedAt := time.Now().UTC().Format(time.RFC3339)
	patchBody := map[string]any{
		"spec": map[string]any{
			"template": map[string]any{
				"metadata": map[string]any{
					"annotations": map[string]string{
						"kubectl.kubernetes.io/restartedAt": restartedAt,
					},
				},
			},
		},
	}
	rawPatch, err := json.Marshal(patchBody)
	if err != nil {
		return nil, err
	}
	if _, err := c.Clientset.AppsV1().Deployments(ns).Patch(
		ctx, name, types.StrategicMergePatchType, rawPatch, metav1.PatchOptions{},
	); err != nil {
		return nil, fmt.Errorf("patch deployment restart: %w", err)
	}

	verified, after, verifyErr := c.verifyDeploymentReady(ctx, ns, name, desired)
	res := map[string]any{
		"action":       "restart_deployment",
		"namespace":    ns,
		"deployment":   name,
		"restarted_at": restartedAt,
		"before_state": before,
		"after_state":  after,
		"verified":     verified,
	}
	if verifyErr != nil {
		res["verify_note"] = verifyErr.Error()
	}
	return res, nil
}

// ScaleDeployment scales a Deployment within hardcoded min/max guardrails
// and polls ReadyReplicas to verify the scale took effect.
func (c *Client) ScaleDeployment(ctx context.Context, args map[string]any) (any, error) {
	ns := strArg(args, "namespace", c.DefaultNamespace)
	name := strArg(args, "name", strArg(args, "workload", ""))
	if name == "" {
		return nil, fmt.Errorf("args.name (deployment) is required")
	}
	target := int32(int64Arg(args, "replicas", -1))
	pol := c.policy()
	if target < pol.MinReplicas || target > pol.MaxReplicas {
		return nil, fmt.Errorf("replicas %d out of allowed guardrail range [%d, %d]", target, pol.MinReplicas, pol.MaxReplicas)
	}

	dep, err := c.Clientset.AppsV1().Deployments(ns).Get(ctx, name, metav1.GetOptions{})
	if err != nil {
		return nil, err
	}
	prev := int32(1)
	if dep.Spec.Replicas != nil {
		prev = *dep.Spec.Replicas
	}
	before := map[string]any{
		"replicas":       prev,
		"ready_replicas": dep.Status.ReadyReplicas,
	}

	patchBody := map[string]any{
		"spec": map[string]any{
			"replicas": target,
		},
	}
	rawPatch, err := json.Marshal(patchBody)
	if err != nil {
		return nil, err
	}
	if _, err := c.Clientset.AppsV1().Deployments(ns).Patch(
		ctx, name, types.StrategicMergePatchType, rawPatch, metav1.PatchOptions{},
	); err != nil {
		return nil, fmt.Errorf("patch deployment scale: %w", err)
	}

	verified, after, verifyErr := c.verifyDeploymentReady(ctx, ns, name, target)
	res := map[string]any{
		"action":          "scale_deployment",
		"namespace":       ns,
		"deployment":      name,
		"target_replicas": target,
		"before_state":    before,
		"after_state":     after,
		"verified":        verified,
	}
	if verifyErr != nil {
		res["verify_note"] = verifyErr.Error()
	}
	return res, nil
}

func (c *Client) verifyDeploymentReady(ctx context.Context, ns, name string, expected int32) (bool, map[string]any, error) {
	pol := c.policy()
	vctx, cancel := context.WithTimeout(ctx, pol.VerifyTimeout)
	defer cancel()

	var last map[string]any
	ticker := time.NewTicker(pol.PollInterval)
	defer ticker.Stop()

	for {
		dep, err := c.Clientset.AppsV1().Deployments(ns).Get(vctx, name, metav1.GetOptions{})
		if err != nil {
			return false, last, err
		}
		last = map[string]any{
			"replicas":            dep.Status.Replicas,
			"ready_replicas":      dep.Status.ReadyReplicas,
			"updated_replicas":    dep.Status.UpdatedReplicas,
			"available_replicas":  dep.Status.AvailableReplicas,
			"unavailable_replicas": dep.Status.UnavailableReplicas,
		}
		if dep.Status.ReadyReplicas == expected && dep.Status.UnavailableReplicas == 0 {
			return true, last, nil
		}
		select {
		case <-vctx.Done():
			return false, last, fmt.Errorf("verification timed out waiting for ready_replicas=%d (got %d)", expected, dep.Status.ReadyReplicas)
		case <-ticker.C:
		}
	}
}
