package audit

import (
	"encoding/json"
	"log"
	"os"
	"sync"
	"time"
)

// Entry captures a structured, redacted audit record for every tool invocation.
type Entry struct {
	Timestamp   time.Time      `json:"timestamp"`
	EvidenceRef string         `json:"evidence_ref"`
	TraceID     string         `json:"trace_id,omitempty"`
	Tool        string         `json:"tool"`
	RiskLevel   string         `json:"risk_level"`
	Namespace   string         `json:"namespace,omitempty"`
	ArgsSHA256  string         `json:"args_sha256,omitempty"`
	ApprovalID  string         `json:"approval_id,omitempty"`
	Approver    string         `json:"approver,omitempty"`
	BeforeState map[string]any `json:"before_state,omitempty"`
	AfterState  map[string]any `json:"after_state,omitempty"`
	Verified    *bool          `json:"verified,omitempty"`
	LatencyMs   int64          `json:"latency_ms"`
	OK          bool           `json:"ok"`
	Error       string         `json:"error,omitempty"`
}

// Logger writes JSONL audit entries to stdout (and optional file) and keeps a bounded ring buffer.
type Logger struct {
	mu       sync.Mutex
	filePath string
	maxRing  int
	entries  []Entry
}

func NewLogger(filePath string, maxRing int) *Logger {
	if maxRing <= 0 {
		maxRing = 200
	}
	return &Logger{
		filePath: filePath,
		maxRing:  maxRing,
		entries:  make([]Entry, 0, maxRing),
	}
}

func (l *Logger) Record(e Entry) {
	if e.Timestamp.IsZero() {
		e.Timestamp = time.Now().UTC()
	}
	b, err := json.Marshal(e)
	if err == nil {
		log.Printf("AUDIT %s", string(b))
		if l.filePath != "" {
			if f, ferr := os.OpenFile(l.filePath, os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0o600); ferr == nil {
				_, _ = f.Write(append(b, '\n'))
				_ = f.Close()
			}
		}
	}
	l.mu.Lock()
	defer l.mu.Unlock()
	if len(l.entries) >= l.maxRing {
		copy(l.entries, l.entries[1:])
		l.entries[len(l.entries)-1] = e
	} else {
		l.entries = append(l.entries, e)
	}
}

func (l *Logger) Recent(limit int) []Entry {
	l.mu.Lock()
	defer l.mu.Unlock()
	if limit <= 0 || limit > len(l.entries) {
		limit = len(l.entries)
	}
	out := make([]Entry, limit)
	copy(out, l.entries[len(l.entries)-limit:])
	return out
}
