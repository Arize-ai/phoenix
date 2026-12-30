package main

import (
	"context"
	"fmt"
	"log"
	"strings"

	"github.com/anthropics/anthropic-sdk-go"
	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/codes"
)

const prompt = "Use bash to compute the first 10 Fibonacci numbers. " +
	"Reply with only the numbers, comma-separated."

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
	client := anthropic.NewClient()

	environment, err := client.Beta.Environments.New(ctx,
		anthropic.BetaEnvironmentNewParams{
			Name: "phoenix-tracing-example",
			Config: anthropic.BetaEnvironmentNewParamsConfigUnion{
				OfCloud: &anthropic.BetaCloudConfigParams{
					Networking: anthropic.BetaCloudConfigParamsNetworkingUnion{
						OfLimited: &anthropic.BetaLimitedNetworkParams{},
					},
				},
			},
		})
	if err != nil {
		return fmt.Errorf("create environment: %w", err)
	}

	agent, err := client.Beta.Agents.New(ctx, anthropic.BetaAgentNewParams{
		Name: "Fibonacci Agent",
		Model: anthropic.BetaManagedAgentsModelConfigParams{
			ID: "claude-opus-5-5",
		},
		System: anthropic.String(
			"You are a concise assistant. Use bash to compute answers."),
		Tools: []anthropic.BetaAgentNewParamsToolUnion{{
			OfAgentToolset20260401: toolset(),
		}},
	})
	if err != nil {
		return fmt.Errorf("create agent: %w", err)
	}

	ctx, span := otel.Tracer("claude-managed-agents-example").
		Start(ctx, "fibonacci-agent")
	defer span.End()
	span.SetAttributes(
		attribute.String("openinference.span.kind", "CHAIN"),
		attribute.String("input.value", prompt),
	)

	reply, err := runSession(ctx, client, agent, environment.ID)
	if err != nil {
		span.SetStatus(codes.Error, err.Error())
		return err
	}
	span.SetAttributes(attribute.String("output.value", reply))
	span.SetStatus(codes.Ok, "")
	fmt.Println(reply)
	return nil
}

func runSession(
	ctx context.Context,
	client anthropic.Client,
	agent *anthropic.BetaManagedAgentsAgent,
	environmentID string,
) (string, error) {
	session, err := client.Beta.Sessions.New(ctx, anthropic.BetaSessionNewParams{
		Agent: anthropic.BetaSessionNewParamsAgentUnion{
			OfBetaManagedAgentsAgents: &anthropic.BetaManagedAgentsAgentParams{
				Type:    anthropic.BetaManagedAgentsAgentParamsTypeAgent,
				ID:      agent.ID,
				Version: anthropic.Int(agent.Version),
			},
		},
		EnvironmentID: environmentID,
	})
	if err != nil {
		return "", fmt.Errorf("create session: %w", err)
	}

	// Open the stream before sending the message so no events are missed.
	stream := client.Beta.Sessions.Events.StreamEvents(ctx, session.ID,
		anthropic.BetaSessionEventStreamParams{})
	defer stream.Close()

	message := anthropic.BetaManagedAgentsUserMessageEventParams{
		Type: anthropic.BetaManagedAgentsUserMessageEventParamsTypeUserMessage,
		Content: []anthropic.
			BetaManagedAgentsUserMessageEventParamsContentUnion{{
			OfText: &anthropic.BetaManagedAgentsTextBlockParam{
				Type: anthropic.BetaManagedAgentsTextBlockTypeText,
				Text: prompt,
			},
		}},
	}
	_, err = client.Beta.Sessions.Events.Send(ctx, session.ID,
		anthropic.BetaSessionEventSendParams{
			Events: []anthropic.BetaManagedAgentsEventParamsUnion{
				{OfUserMessage: &message},
			},
		})
	if err != nil {
		return "", fmt.Errorf("send message: %w", err)
	}

	var replies []string
events:
	for stream.Next() {
		switch event := stream.Current().AsAny().(type) {
		case anthropic.BetaManagedAgentsAgentMessageEvent:
			for _, block := range event.Content {
				replies = append(replies, block.Text)
			}
		case anthropic.BetaManagedAgentsSessionStatusIdleEvent:
			if event.StopReason.Type != "requires_action" {
				break events
			}
		case anthropic.BetaManagedAgentsSessionStatusTerminatedEvent:
			break events
		}
	}
	if err := stream.Err(); err != nil {
		return "", fmt.Errorf("stream: %w", err)
	}
	return strings.Join(replies, "\n"), nil
}

func toolset() *anthropic.BetaManagedAgentsAgentToolset20260401Params {
	allow := anthropic.BetaManagedAgentsAlwaysAllowPolicyParam{
		Type: anthropic.BetaManagedAgentsAlwaysAllowPolicyTypeAlwaysAllow,
	}
	ts := &anthropic.BetaManagedAgentsAgentToolset20260401Params{
		Configs: []anthropic.BetaManagedAgentsAgentToolConfigParamsUnion{
			{OfWebFetch: &anthropic.BetaManagedAgentsWebFetchToolConfigParams{
				Enabled: anthropic.Bool(false),
			}},
			{OfWebSearch: &anthropic.BetaManagedAgentsWebSearchToolConfigParams{
				Enabled: anthropic.Bool(false),
			}},
		},
	}
	ts.Type = anthropic.
		BetaManagedAgentsAgentToolset20260401ParamsTypeAgentToolset20260401
	ts.DefaultConfig.PermissionPolicy.OfAlwaysAllow = &allow
	return ts
}
