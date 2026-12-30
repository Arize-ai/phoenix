//go:build decisions

// docs:start decisions
package main

import (
	"context"
	"fmt"
	"log"
	"os"

	"github.com/openai/openai-go/v3"
	"github.com/openai/openai-go/v3/option"
	"go.opentelemetry.io/otel"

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
	defer tp.Shutdown(ctx)

	client := openai.NewClient(
		option.WithAPIKey(os.Getenv("OPENAI_API_KEY")),
		option.WithMiddleware(openaiotel.Middleware(otel.Tracer("openai-go-app"))),
	)

	decision, err := client.Decisions.New(ctx, openai.DecisionNewParams{
		Model: "gpt-6-luna",
		Input: openai.DecisionNewParamsInputUnion{
			OfString: openai.String("I was charged twice for my order."),
		},
		Questions: []openai.DecisionNewParamsQuestionUnion{
			{OfPredicate: &openai.DecisionNewParamsQuestionPredicate{
				Name:         openai.String("is_refund"),
				Instructions: openai.DecisionNewParamsQuestionPredicateInstructionsUnion{OfString: openai.String("Is this a refund request?")},
			}},
			{OfChoice: &openai.DecisionNewParamsQuestionChoice{
				Name:         openai.String("department"),
				Instructions: openai.DecisionNewParamsQuestionChoiceInstructionsUnion{OfString: openai.String("Which department should handle this complaint?")},
				Choices: []openai.DecisionNewParamsQuestionChoiceChoice{
					{
						Value:       openai.DecisionNewParamsQuestionChoiceChoiceValueUnion{OfString: openai.String("billing")},
						Description: openai.String("Payments, invoices, and refunds."),
					},
					{
						Value:       openai.DecisionNewParamsQuestionChoiceChoiceValueUnion{OfString: openai.String("technical")},
						Description: openai.String("Problems using the product."),
					},
					{
						Value:       openai.DecisionNewParamsQuestionChoiceChoiceValueUnion{OfString: openai.String("shipping")},
						Description: openai.String("Delivery and tracking."),
					},
				},
			}},
			{OfScore: &openai.DecisionNewParamsQuestionScore{
				Name:         openai.String("urgency"),
				Instructions: openai.DecisionNewParamsQuestionScoreInstructionsUnion{OfString: openai.String("How urgent is this message?")},
				Levels: []openai.DecisionNewParamsQuestionScoreLevel{
					{Label: "low", Description: openai.String("Can wait a week.")},
					{Label: "medium"},
					{Label: "high", Description: openai.String("Needs a reply today.")},
				},
			}},
		},
	})
	if err != nil {
		return fmt.Errorf("openai decision: %w", err)
	}
	for _, answer := range decision.Answers {
		fmt.Println(answer.RawJSON())
	}
	return nil
}

// docs:end decisions

// postDecision is the openai-go v1 form of the request above. It is
// type-checked here but not run.
func postDecision(ctx context.Context, client openai.Client) error {
	// docs:start post
	var res struct {
		Answers []map[string]any `json:"answers"`
	}
	err := client.Post(ctx, "decisions", map[string]any{
		"model": "gpt-6-luna",
		"input": "I was charged twice for my order.",
		"questions": []map[string]any{
			{"type": "predicate", "name": "is_refund", "instructions": "Is this a refund request?"},
		},
	}, &res)
	// docs:end post
	fmt.Println(res.Answers)
	return err
}
