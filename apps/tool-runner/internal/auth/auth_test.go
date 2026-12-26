package auth

import (
	"bufio"
	"context"
	"encoding/json"
	"fmt"
	"net"
	"strings"
	"testing"
	"time"
)

func TestAuthorizerVerifyWriteAndReplayProtection(t *testing.T) {
	store := NewMemoryTicketStore()
	az := NewAuthorizer(store, []string{"ops-lab", "default"})

	args := map[string]any{"namespace": "ops-lab", "name": "payment", "replicas": 3}
	hash, err := CanonicalArgsSHA256("k8s.scale_deployment", args)
	if err != nil {
		t.Fatal(err)
	}

	store.Put("tk-1", TicketPayload{
		ApprovalID: "appr_1",
		Tool:       "k8s.scale_deployment",
		Namespace:  "ops-lab",
		ArgsSHA256: hash,
		Approver:   "sre-lead",
		ExpiresAt:  time.Now().Add(5 * time.Minute).Unix(),
	})

	// 1. Tampered args must fail (and consumes ticket if attempted? Wait: hash mismatch fails!)
	store.Put("tk-tamper", TicketPayload{
		ApprovalID: "appr_2",
		Tool:       "k8s.scale_deployment",
		Namespace:  "ops-lab",
		ArgsSHA256: hash,
		Approver:   "sre-lead",
		ExpiresAt:  time.Now().Add(5 * time.Minute).Unix(),
	})
	tampered := map[string]any{"namespace": "ops-lab", "name": "payment", "replicas": 9}
	if _, _, err := az.VerifyWrite(context.Background(), "tk-tamper", "k8s.scale_deployment", "ops-lab", tampered); err == nil {
		t.Fatalf("expected tampered args to be rejected")
	}

	// 2. Protected namespace kube-system must fail even before ticket check
	if _, _, err := az.VerifyWrite(context.Background(), "tk-1", "k8s.scale_deployment", "kube-system", args); err == nil {
		t.Fatalf("expected kube-system to be rejected")
	}

	// 3. Valid ticket succeeds once
	p, gotHash, err := az.VerifyWrite(context.Background(), "tk-1", "k8s.scale_deployment", "ops-lab", args)
	if err != nil {
		t.Fatalf("expected valid ticket to succeed, got %v", err)
	}
	if p.Approver != "sre-lead" || gotHash != hash {
		t.Fatalf("unexpected payload/hash")
	}

	// 4. Replaying the same ticket must fail
	if _, _, err := az.VerifyWrite(context.Background(), "tk-1", "k8s.scale_deployment", "ops-lab", args); err == nil {
		t.Fatalf("expected replayed ticket to be rejected")
	}
}

func TestRedisTicketStoreGETDEL(t *testing.T) {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer ln.Close()

	payloadBytes, _ := json.Marshal(TicketPayload{
		ApprovalID: "appr_redis",
		Tool:       "k8s.restart_deployment",
		Namespace:  "ops-lab",
		ArgsSHA256: "abc123",
		Approver:   "admin",
		ExpiresAt:  time.Now().Add(time.Minute).Unix(),
	})

	go func() {
		conn, err := ln.Accept()
		if err != nil {
			return
		}
		defer conn.Close()
		br := bufio.NewReader(conn)
		// Read RESP array for GETDEL
		line, _ := br.ReadString('\n')
		if !strings.HasPrefix(line, "*2") {
			return
		}
		for i := 0; i < 4; i++ {
			_, _ = br.ReadString('\n')
		}
		fmt.Fprintf(conn, "$%d\r\n%s\r\n", len(payloadBytes), string(payloadBytes))
	}()

	rs, err := NewRedisTicketStore("redis://" + ln.Addr().String() + "/0")
	if err != nil {
		t.Fatal(err)
	}
	got, err := rs.Consume(context.Background(), "tk-redis")
	if err != nil {
		t.Fatalf("Consume error: %v", err)
	}
	if got == nil || got.ApprovalID != "appr_redis" {
		t.Fatalf("unexpected payload: %+v", got)
	}
}
