package server

import (
	"context"
	"fmt"

	"golang.org/x/time/rate"
)

// ConcurrencyLimiter protects downstream K8s/Prometheus APIs from runaway agent loops
// via a token-bucket QPS limiter plus a bounded in-flight semaphore.
type ConcurrencyLimiter struct {
	rl  *rate.Limiter
	sem chan struct{}
}

// NewConcurrencyLimiter creates a limiter with max QPS, burst, and max concurrent calls.
func NewConcurrencyLimiter(qps float64, burst, maxConcurrent int) *ConcurrencyLimiter {
	if qps <= 0 {
		qps = 10
	}
	if burst <= 0 {
		burst = 20
	}
	if maxConcurrent <= 0 {
		maxConcurrent = 16
	}
	return &ConcurrencyLimiter{
		rl:  rate.NewLimiter(rate.Limit(qps), burst),
		sem: make(chan struct{}, maxConcurrent),
	}
}

// Acquire checks rate limit and acquires a concurrency slot.
// Caller must invoke the returned release function when done.
func (l *ConcurrencyLimiter) Acquire(ctx context.Context) (func(), error) {
	if !l.rl.Allow() {
		return nil, fmt.Errorf("rate limit exceeded")
	}
	select {
	case l.sem <- struct{}{}:
		return func() { <-l.sem }, nil
	case <-ctx.Done():
		return nil, ctx.Err()
	default:
		return nil, fmt.Errorf("concurrency limit exceeded")
	}
}
