package redact

import (
	"strings"
	"testing"
)

func TestTextRedactsSecrets(t *testing.T) {
	in := strings.Join([]string{
		"Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcDEF123456",
		"aws_key=AKIAIOSFODNN7EXAMPLE",
		"api_key=sk-1234567890abcdefghij",
		"db=postgres://admin:SuperSecret99@db.internal:5432/app",
		"password=my-prod-pass",
	}, "\n")

	out := Text(in)
	for _, leaked := range []string{"eyJhbGciOiJIUzI1NiJ9", "AKIAIOSFODNN7EXAMPLE", "sk-1234567890abcdefghij", "SuperSecret99", "my-prod-pass"} {
		if strings.Contains(out, leaked) {
			t.Fatalf("expected %q to be redacted, got:\n%s", leaked, out)
		}
	}
	if !strings.Contains(out, "[REDACTED]") {
		t.Fatalf("expected [REDACTED] placeholder in output")
	}
}

func TestValueRedactsNestedMaps(t *testing.T) {
	in := map[string]any{
		"pod":   "payment-abc",
		"token": "raw-token-value",
		"env": map[string]any{
			"DB_PASSWORD": "secret",
			"NORMAL":      "ok",
		},
	}
	out := Value(in).(map[string]any)
	if out["token"] != "[REDACTED]" {
		t.Fatalf("expected token key redacted, got %v", out["token"])
	}
	env := out["env"].(map[string]any)
	if env["DB_PASSWORD"] != "[REDACTED]" || env["NORMAL"] != "ok" {
		t.Fatalf("unexpected env redaction: %v", env)
	}
}

func TestTrimLogsExtractsErrorsAndBoundsSize(t *testing.T) {
	var lines []string
	lines = append(lines, "INFO boot ok")
	lines = append(lines, "ERROR db connection refused password=topsecret")
	for i := 0; i < 200; i++ {
		lines = append(lines, "INFO heartbeat tick")
	}
	res := TrimLogs(strings.Join(lines, "\n"), 50, 4096)
	if !res.Truncated {
		t.Fatalf("expected truncated=true")
	}
	if res.TotalLines != 202 {
		t.Fatalf("expected total_lines=202, got %d", res.TotalLines)
	}
	if len(res.ErrorHighlights) != 1 {
		t.Fatalf("expected 1 error highlight, got %d", len(res.ErrorHighlights))
	}
	if strings.Contains(res.ErrorHighlights[0], "topsecret") {
		t.Fatalf("expected secret in error highlight to be redacted: %s", res.ErrorHighlights[0])
	}
}
