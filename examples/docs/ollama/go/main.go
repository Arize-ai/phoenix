package main

import (
	"context"
	"fmt"
	"log"
	"os"

	"github.com/openai/openai-go/v3"
	"github.com/openai/openai-go/v3/option"
	"github.com/openai/openai-go/v3/shared"
	"go.opentelemetry.io/otel"

	"github.com/Arize-ai/openinference/go/openinference-instrumentation"
	openaiotel "github.com/Arize-ai/openinference/go/openinference-instrumentation-openai-go"
)

func main() {
	if err := run(context.Background()); err != nil {
		log.Fatal(err)
	}
}

func run(ctx context.Context) error {
	tp, err := initTracer(ctx)
	if err != nil {
		return fmt.Errorf("initialize tracer: %w", err)
	}
	// Shutdown flushes the spans, so it runs before main exits, error or not.
	defer tp.Shutdown(ctx)

	baseURL := os.Getenv("OLLAMA_BASE_URL")
	if baseURL == "" {
		baseURL = "http://127.0.0.1:11434/v1/"
	}
	// The client requires an API key value, which a local Ollama server ignores.
	client := openai.NewClient(
		option.WithAPIKey("ollama"),
		option.WithBaseURL(baseURL),
		option.WithMiddleware(openaiotel.Middleware(otel.Tracer("ollama-go-app"))),
	)
	ctx = instrumentation.WithSession(ctx, "ollama-session")

	response, err := client.Chat.Completions.New(ctx, openai.ChatCompletionNewParams{
		Model: shared.ChatModel("llama3.2:1b"),
		Messages: []openai.ChatCompletionMessageParamUnion{
			openai.UserMessage("Explain why local language models are useful."),
		},
	})
	if err != nil {
		return fmt.Errorf("ollama completion: %w", err)
	}
	fmt.Println(response.Choices[0].Message.Content)
	return nil
}
