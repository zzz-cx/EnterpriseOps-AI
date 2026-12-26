package k8s

import (
	"fmt"

	"k8s.io/client-go/kubernetes"
	"k8s.io/client-go/rest"
	"k8s.io/client-go/tools/clientcmd"
)

// Client wraps a typed Kubernetes clientset.
type Client struct {
	Clientset        kubernetes.Interface
	DefaultNamespace string
	WritePolicy      WritePolicy
}

// NewFromKubeconfig builds a client from kubeconfig file (cluster-external access).
func NewFromKubeconfig(kubeconfigPath, contextName, defaultNS string) (*Client, error) {
	if kubeconfigPath == "" {
		return nil, fmt.Errorf("kubeconfig path is empty; set KUBECONFIG or TOOL_RUNNER_KUBECONFIG")
	}
	loadingRules := &clientcmd.ClientConfigLoadingRules{ExplicitPath: kubeconfigPath}
	overrides := &clientcmd.ConfigOverrides{}
	if contextName != "" {
		overrides.CurrentContext = contextName
	}
	cfg, err := clientcmd.NewNonInteractiveDeferredLoadingClientConfig(loadingRules, overrides).ClientConfig()
	if err != nil {
		return nil, fmt.Errorf("load kubeconfig: %w", err)
	}
	return newFromREST(cfg, defaultNS)
}

// NewInCluster builds a client using in-cluster service account.
func NewInCluster(defaultNS string) (*Client, error) {
	cfg, err := rest.InClusterConfig()
	if err != nil {
		return nil, fmt.Errorf("in-cluster config: %w", err)
	}
	return newFromREST(cfg, defaultNS)
}

func newFromREST(cfg *rest.Config, defaultNS string) (*Client, error) {
	cs, err := kubernetes.NewForConfig(cfg)
	if err != nil {
		return nil, fmt.Errorf("clientset: %w", err)
	}
	if defaultNS == "" {
		defaultNS = "default"
	}
	return &Client{Clientset: cs, DefaultNamespace: defaultNS}, nil
}

func strArg(args map[string]any, key, fallback string) string {
	if v, ok := args[key]; ok {
		if s, ok := v.(string); ok && s != "" {
			return s
		}
	}
	return fallback
}

func boolArg(args map[string]any, key string, fallback bool) bool {
	if v, ok := args[key]; ok {
		switch t := v.(type) {
		case bool:
			return t
		case string:
			return t == "true" || t == "1"
		}
	}
	return fallback
}

func int64Arg(args map[string]any, key string, fallback int64) int64 {
	if v, ok := args[key]; ok {
		switch t := v.(type) {
		case float64:
			return int64(t)
		case int:
			return int64(t)
		case int64:
			return t
		}
	}
	return fallback
}
