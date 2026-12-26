package k8s

import (
	"context"
	"fmt"

	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
)

// ListPods returns summarized pod statuses in a namespace.
func (c *Client) ListPods(ctx context.Context, args map[string]any) (any, error) {
	ns := strArg(args, "namespace", c.DefaultNamespace)
	label := strArg(args, "label_selector", "")
	field := strArg(args, "field_selector", "")

	list, err := c.Clientset.CoreV1().Pods(ns).List(ctx, metav1.ListOptions{
		LabelSelector: label,
		FieldSelector: field,
		Limit:         100,
	})
	if err != nil {
		return nil, err
	}

	items := make([]map[string]any, 0, len(list.Items))
	for _, p := range list.Items {
		restarts := int32(0)
		ready := 0
		total := len(p.Status.ContainerStatuses)
		for _, cs := range p.Status.ContainerStatuses {
			restarts += cs.RestartCount
			if cs.Ready {
				ready++
			}
		}
		items = append(items, map[string]any{
			"name":      p.Name,
			"namespace": p.Namespace,
			"phase":     string(p.Status.Phase),
			"ready":     fmt.Sprintf("%d/%d", ready, total),
			"restarts":  restarts,
			"node":      p.Spec.NodeName,
			"labels":    p.Labels,
		})
	}
	return map[string]any{
		"namespace": ns,
		"count":     len(items),
		"pods":      items,
	}, nil
}

// GetPod returns one pod summary + container states.
func (c *Client) GetPod(ctx context.Context, args map[string]any) (any, error) {
	ns := strArg(args, "namespace", c.DefaultNamespace)
	name := strArg(args, "name", "")
	if name == "" {
		return nil, fmt.Errorf("args.name (pod name) is required")
	}
	p, err := c.Clientset.CoreV1().Pods(ns).Get(ctx, name, metav1.GetOptions{})
	if err != nil {
		return nil, err
	}
	containers := make([]map[string]any, 0, len(p.Status.ContainerStatuses))
	for _, cs := range p.Status.ContainerStatuses {
		state := "unknown"
		reason := ""
		exitCode := int32(0)
		if cs.State.Running != nil {
			state = "running"
		} else if cs.State.Waiting != nil {
			state = "waiting"
			reason = cs.State.Waiting.Reason
		} else if cs.State.Terminated != nil {
			state = "terminated"
			reason = cs.State.Terminated.Reason
			exitCode = cs.State.Terminated.ExitCode
		}
		lastReason := ""
		if cs.LastTerminationState.Terminated != nil {
			lastReason = cs.LastTerminationState.Terminated.Reason
		}
		containers = append(containers, map[string]any{
			"name":            cs.Name,
			"ready":           cs.Ready,
			"restarts":        cs.RestartCount,
			"state":           state,
			"reason":          reason,
			"exit_code":       exitCode,
			"last_terminated": lastReason,
			"image":           cs.Image,
		})
	}
	return map[string]any{
		"name":       p.Name,
		"namespace":  p.Namespace,
		"phase":      string(p.Status.Phase),
		"node":       p.Spec.NodeName,
		"labels":     p.Labels,
		"containers": containers,
		"conditions": podConditions(p.Status.Conditions),
	}, nil
}

func podConditions(conds []corev1.PodCondition) []map[string]any {
	out := make([]map[string]any, 0, len(conds))
	for _, c := range conds {
		out = append(out, map[string]any{
			"type":    string(c.Type),
			"status":  string(c.Status),
			"reason":  c.Reason,
			"message": c.Message,
		})
	}
	return out
}
