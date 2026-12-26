package k8s

import (
	"context"
	"fmt"
	"io"
	"strings"

	"github.com/enterpriseops-ai/tool-runner/internal/redact"
	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
)

// GetEvents lists recent events, optionally filtered by involved object name prefix/workload.
func (c *Client) GetEvents(ctx context.Context, args map[string]any) (any, error) {
	ns := strArg(args, "namespace", c.DefaultNamespace)
	workload := strArg(args, "workload", strArg(args, "name", ""))

	list, err := c.Clientset.CoreV1().Events(ns).List(ctx, metav1.ListOptions{
		Limit: 100,
	})
	if err != nil {
		return nil, err
	}

	items := make([]map[string]any, 0)
	for _, e := range list.Items {
		if workload != "" {
			obj := e.InvolvedObject.Name
			if obj != workload && !strings.HasPrefix(obj, workload+"-") && !strings.Contains(obj, workload) {
				continue
			}
		}
		items = append(items, map[string]any{
			"type":           e.Type,
			"reason":         e.Reason,
			"message":        e.Message,
			"count":          e.Count,
			"last_timestamp": e.LastTimestamp.Time,
			"involved": map[string]any{
				"kind": e.InvolvedObject.Kind,
				"name": e.InvolvedObject.Name,
			},
		})
		if len(items) >= 50 {
			break
		}
	}
	return map[string]any{
		"namespace": ns,
		"filter":    workload,
		"count":     len(items),
		"events":    items,
	}, nil
}

// GetLogs fetches container logs for a pod.
func (c *Client) GetLogs(ctx context.Context, args map[string]any) (any, error) {
	ns := strArg(args, "namespace", c.DefaultNamespace)
	name := strArg(args, "name", "")
	if name == "" {
		// allow resolving by workload prefix: pick first matching pod
		workload := strArg(args, "workload", "")
		if workload == "" {
			return nil, fmt.Errorf("args.name or args.workload is required")
		}
		list, err := c.Clientset.CoreV1().Pods(ns).List(ctx, metav1.ListOptions{Limit: 50})
		if err != nil {
			return nil, err
		}
		for _, p := range list.Items {
			if strings.HasPrefix(p.Name, workload) || strings.Contains(p.Name, workload) {
				name = p.Name
				break
			}
		}
		if name == "" {
			return nil, fmt.Errorf("no pod found matching workload=%s in ns=%s", workload, ns)
		}
	}

	tail := int64Arg(args, "tail_lines", 200)
	if tail <= 0 || tail > 2000 {
		tail = 200
	}
	previous := boolArg(args, "previous", false)
	container := strArg(args, "container", "")

	opts := &corev1.PodLogOptions{
		TailLines: &tail,
		Previous:  previous,
	}
	if container != "" {
		opts.Container = container
	}

	req := c.Clientset.CoreV1().Pods(ns).GetLogs(name, opts)
	stream, err := req.Stream(ctx)
	if err != nil {
		return nil, err
	}
	defer stream.Close()

	buf := &strings.Builder{}
	limited := io.LimitReader(stream, 256*1024) // 256KB cap
	_, err = io.Copy(buf, limited)
	if err != nil {
		return nil, err
	}

	trimmed := redact.TrimLogs(buf.String(), int(tail), 16*1024)
	return map[string]any{
		"namespace":        ns,
		"pod":              name,
		"container":        container,
		"previous":         previous,
		"tail_lines":       tail,
		"line_count":       trimmed.TotalLines,
		"truncated":        trimmed.Truncated,
		"error_highlights": trimmed.ErrorHighlights,
		"logs":             trimmed.Logs,
	}, nil
}

// GetDeployment returns deployment status summary.
func (c *Client) GetDeployment(ctx context.Context, args map[string]any) (any, error) {
	ns := strArg(args, "namespace", c.DefaultNamespace)
	name := strArg(args, "name", strArg(args, "workload", ""))
	if name == "" {
		return nil, fmt.Errorf("args.name (deployment) is required")
	}
	d, err := c.Clientset.AppsV1().Deployments(ns).Get(ctx, name, metav1.GetOptions{})
	if err != nil {
		return nil, err
	}
	images := []string{}
	for _, ctn := range d.Spec.Template.Spec.Containers {
		images = append(images, ctn.Image)
	}
	return map[string]any{
		"name":              d.Name,
		"namespace":         d.Namespace,
		"replicas":          d.Status.Replicas,
		"ready_replicas":    d.Status.ReadyReplicas,
		"updated_replicas":  d.Status.UpdatedReplicas,
		"available":         d.Status.AvailableReplicas,
		"unavailable":       d.Status.UnavailableReplicas,
		"images":            images,
		"labels":            d.Labels,
		"selector":          d.Spec.Selector.MatchLabels,
	}, nil
}
