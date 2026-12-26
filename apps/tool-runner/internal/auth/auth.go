package auth

import (
	"bufio"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/url"
	"strconv"
	"strings"
	"sync"
	"time"
)

const TicketKeyPrefix = "enterpriseops:approval:ticket:"

var forbiddenNamespaces = map[string]bool{
	"kube-system":     true,
	"kube-public":     true,
	"kube-node-lease": true,
}

// TicketPayload is stored in Redis by the API when an approval is granted,
// and atomically consumed via GETDEL by tool-runner before executing a write tool.
type TicketPayload struct {
	ApprovalID string `json:"approval_id"`
	Tool       string `json:"tool"`
	Namespace  string `json:"namespace"`
	ArgsSHA256 string `json:"args_sha256"`
	Approver   string `json:"approver"`
	ExpiresAt  int64  `json:"expires_at"` // Unix seconds
}

// TicketStore atomically consumes one-time approval tickets.
type TicketStore interface {
	Consume(ctx context.Context, ticket string) (*TicketPayload, error)
}

// CanonicalArgsSHA256 computes a deterministic SHA-256 hex digest of (tool, args).
// Go's encoding/json sorts map keys lexicographically and produces compact JSON
// without extra spaces, matching Python's json.dumps(..., sort_keys=True, separators=(",", ":")).
func CanonicalArgsSHA256(tool string, args map[string]any) (string, error) {
	if args == nil {
		args = map[string]any{}
	}
	payload := map[string]any{
		"args": args,
		"tool": tool,
	}
	b, err := json.Marshal(payload)
	if err != nil {
		return "", err
	}
	sum := sha256.Sum256(b)
	return hex.EncodeToString(sum[:]), nil
}

// Authorizer enforces namespace guardrails, parameter hash pinning, and one-time ticket consumption.
type Authorizer struct {
	store             TicketStore
	allowedNamespaces map[string]bool
	now               func() time.Time
}

// NewAuthorizer builds a write-operation authorizer.
func NewAuthorizer(store TicketStore, allowedNamespaces []string) *Authorizer {
	allowed := map[string]bool{}
	for _, ns := range allowedNamespaces {
		ns = strings.TrimSpace(ns)
		if ns != "" {
			allowed[ns] = true
		}
	}
	return &Authorizer{
		store:             store,
		allowedNamespaces: allowed,
		now:               time.Now,
	}
}

// CheckNamespace verifies the target namespace is permitted for write operations.
func (a *Authorizer) CheckNamespace(ns string) error {
	ns = strings.TrimSpace(ns)
	if ns == "" {
		return errors.New("namespace is required for write operations")
	}
	if forbiddenNamespaces[ns] {
		return fmt.Errorf("namespace %q is protected and forbidden for write operations", ns)
	}
	if len(a.allowedNamespaces) > 0 && !a.allowedNamespaces[ns] {
		return fmt.Errorf("namespace %q is not in TOOL_RUNNER_ALLOWED_NAMESPACES", ns)
	}
	return nil
}

// VerifyWrite validates namespace guardrails, atomically consumes the one-time ticket,
// checks expiration, tool match, namespace match, and exact SHA-256 args hash match.
func (a *Authorizer) VerifyWrite(ctx context.Context, ticket, tool, namespace string, args map[string]any) (*TicketPayload, string, error) {
	if err := a.CheckNamespace(namespace); err != nil {
		return nil, "", err
	}
	argsHash, err := CanonicalArgsSHA256(tool, args)
	if err != nil {
		return nil, "", fmt.Errorf("hash args: %w", err)
	}
	if strings.TrimSpace(ticket) == "" {
		return nil, argsHash, errors.New("approval ticket is required for write tool")
	}
	if a.store == nil {
		return nil, argsHash, errors.New("approval ticket store is not configured")
	}

	payload, err := a.store.Consume(ctx, ticket)
	if err != nil {
		return nil, argsHash, fmt.Errorf("approval ticket rejected: %w", err)
	}
	if payload == nil {
		return nil, argsHash, errors.New("approval ticket not found or already consumed")
	}
	if payload.ExpiresAt > 0 && a.now().Unix() > payload.ExpiresAt {
		return nil, argsHash, errors.New("approval ticket expired")
	}
	if payload.Tool != tool {
		return nil, argsHash, fmt.Errorf("approval ticket tool mismatch: expected %q, got %q", payload.Tool, tool)
	}
	if payload.Namespace != "" && payload.Namespace != namespace {
		return nil, argsHash, fmt.Errorf("approval ticket namespace mismatch: expected %q, got %q", payload.Namespace, namespace)
	}
	if payload.ArgsSHA256 != argsHash {
		return nil, argsHash, errors.New("approval ticket args_sha256 mismatch (possible parameter tampering)")
	}
	return payload, argsHash, nil
}

// MemoryTicketStore is an in-memory atomic one-time ticket store for tests.
type MemoryTicketStore struct {
	mu      sync.Mutex
	tickets map[string]TicketPayload
}

func NewMemoryTicketStore() *MemoryTicketStore {
	return &MemoryTicketStore{tickets: map[string]TicketPayload{}}
}

func (m *MemoryTicketStore) Put(ticket string, p TicketPayload) {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.tickets[ticket] = p
}

func (m *MemoryTicketStore) Consume(_ context.Context, ticket string) (*TicketPayload, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	p, ok := m.tickets[ticket]
	if !ok {
		return nil, nil
	}
	delete(m.tickets, ticket)
	return &p, nil
}

// RedisTicketStore consumes tickets atomically via Redis GETDEL over RESP2 (zero external deps).
type RedisTicketStore struct {
	addr     string
	password string
	db       int
	timeout  time.Duration
}

// NewRedisTicketStore parses a redis://[:password@]host:port[/db] URL.
func NewRedisTicketStore(redisURL string) (*RedisTicketStore, error) {
	u, err := url.Parse(redisURL)
	if err != nil {
		return nil, fmt.Errorf("parse redis url: %w", err)
	}
	host := u.Host
	if host == "" {
		host = "localhost:6379"
	}
	if !strings.Contains(host, ":") {
		host += ":6379"
	}
	pass := ""
	if u.User != nil {
		pass, _ = u.User.Password()
	}
	db := 0
	if p := strings.TrimPrefix(u.Path, "/"); p != "" {
		if n, err := strconv.Atoi(p); err == nil && n >= 0 {
			db = n
		}
	}
	return &RedisTicketStore{
		addr:     host,
		password: pass,
		db:       db,
		timeout:  5 * time.Second,
	}, nil
}

func (r *RedisTicketStore) Consume(ctx context.Context, ticket string) (*TicketPayload, error) {
	d := net.Dialer{Timeout: r.timeout}
	conn, err := d.DialContext(ctx, "tcp", r.addr)
	if err != nil {
		return nil, fmt.Errorf("redis dial %s: %w", r.addr, err)
	}
	defer conn.Close()

	if deadline, ok := ctx.Deadline(); ok {
		_ = conn.SetDeadline(deadline)
	} else {
		_ = conn.SetDeadline(time.Now().Add(r.timeout))
	}

	br := bufio.NewReader(conn)
	if r.password != "" {
		if _, err := sendRESP(conn, br, "AUTH", r.password); err != nil {
			return nil, fmt.Errorf("redis AUTH: %w", err)
		}
	}
	if r.db > 0 {
		if _, err := sendRESP(conn, br, "SELECT", strconv.Itoa(r.db)); err != nil {
			return nil, fmt.Errorf("redis SELECT: %w", err)
		}
	}
	raw, err := sendRESP(conn, br, "GETDEL", TicketKeyPrefix+ticket)
	if err != nil {
		return nil, fmt.Errorf("redis GETDEL: %w", err)
	}
	if raw == "" {
		return nil, nil
	}
	var payload TicketPayload
	if err := json.Unmarshal([]byte(raw), &payload); err != nil {
		return nil, fmt.Errorf("decode ticket payload: %w", err)
	}
	return &payload, nil
}

func sendRESP(w io.Writer, br *bufio.Reader, args ...string) (string, error) {
	var b strings.Builder
	fmt.Fprintf(&b, "*%d\r\n", len(args))
	for _, a := range args {
		fmt.Fprintf(&b, "$%d\r\n%s\r\n", len(a), a)
	}
	if _, err := io.WriteString(w, b.String()); err != nil {
		return "", err
	}
	line, err := br.ReadString('\n')
	if err != nil {
		return "", err
	}
	line = strings.TrimSuffix(strings.TrimSuffix(line, "\n"), "\r")
	if len(line) == 0 {
		return "", errors.New("empty redis response")
	}
	switch line[0] {
	case '+':
		return line[1:], nil
	case '-':
		return "", errors.New(line[1:])
	case '$':
		n, err := strconv.Atoi(line[1:])
		if err != nil {
			return "", err
		}
		if n < 0 {
			return "", nil // nil bulk string
		}
		buf := make([]byte, n+2)
		if _, err := io.ReadFull(br, buf); err != nil {
			return "", err
		}
		return string(buf[:n]), nil
	default:
		return line[1:], nil
	}
}
