package main

import (
	"context"
	"fmt"
	"log"

	"github.com/anthropics/anthropic-sdk-go"
	"github.com/anthropics/anthropic-sdk-go/option"
	"go.opentelemetry.io/otel"

	"github.com/Arize-ai/openinference/go/openinference-instrumentation"
	anthropicotel "github.com/Arize-ai/openinference/go/openinference-instrumentation-anthropic-sdk-go"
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

	// The client reads ANTHROPIC_API_KEY from the environment.
	client := anthropic.NewClient(
		option.WithMiddleware(anthropicotel.Middleware(otel.Tracer("anthropic-go-app"))),
	)

	ctx = instrumentation.WithSession(ctx, "session-abc")
	ctx = instrumentation.WithUser(ctx, "user-xyz")

	resp, err := client.Messages.New(ctx, anthropic.MessageNewParams{
		Model:     anthropic.ModelClaudeHaiku4_5,
		MaxTokens: 1024,
		Messages: []anthropic.MessageParam{
			anthropic.NewUserMessage(anthropic.NewTextBlock("Write a haiku about recursion.")),
		},
	})
	if err != nil {
		return fmt.Errorf("anthropic message: %w", err)
	}
	for _, block := range resp.Content {
		fmt.Println(block.Text)
	}
	return nil
}
