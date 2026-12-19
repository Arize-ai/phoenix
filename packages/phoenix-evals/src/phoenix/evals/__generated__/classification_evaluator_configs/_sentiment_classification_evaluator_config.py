# This file is generated. Do not edit by hand.
# ruff: noqa: E501

from ._models import (
    ClassificationEvaluatorConfig,
    EvaluatorCategory,
    EvaluatorInput,
    EvaluatorScope,
    PromptMessage,
)

SENTIMENT_CLASSIFICATION_EVALUATOR_CONFIG = ClassificationEvaluatorConfig(
    name="sentiment",
    description="Classify the sentiment a user expresses in a message as positive, negative, or neutral.",
    optimization_direction="neutral",
    messages=[
        PromptMessage(
            role="user",
            content='You are an expert evaluator labeling the sentiment the user expresses in their latest message.\n\nSentiment is how the user feels, as revealed by what they say. Judge the user\'s own expressed affect, not the assistant\'s tone and not whether the topic is inherently pleasant or unpleasant. Use the conversation only to resolve what the latest user message refers to.\n\n<rubric>\n\nPOSITIVE - The latest user message expresses a clearly good feeling the user holds, such as:\n\n- Satisfaction, happiness, relief, or enthusiasm about an outcome, answer, product, service, or their own situation\n- Praise or appreciation that goes beyond a routine courtesy, such as "this is exactly what I needed" or "I\'m thrilled this finally works"\n\nNEGATIVE - The latest user message expresses a clearly bad feeling the user holds, such as:\n\n- Frustration, annoyance, disappointment, anger, sadness, or anxiety\n- Dissatisfaction or complaint about an outcome, product, service, or their own situation, such as "my order still hasn\'t arrived" or "this is a mess"\n- Friction toward the assistant: correcting, challenging, or re-issuing a request because the assistant failed to do something it had the information to get right, such as "no, I asked for this week" or "that is still not what I wanted". Friction toward the assistant always carries negative sentiment, even when phrased flatly and with no explicit emotion words, because the user is reacting to the assistant falling short\n\nNEUTRAL - The latest user message carries no clear affect. This includes:\n\n- A plain question, request, instruction, or statement of fact, even about an unpleasant topic. A calm question about a refund or a cancellation is neutral\n- Steering the assistant toward a direction the user never previously asked for - a refinement, a follow-up, or a change of mind, such as "actually, make it shorter" or "now break this down by region". Redirecting to something new is not friction and, with no other affect, is neutral\n- A terse answer such as "no", "the second one", or "skip"\n- Ordinary courtesy on its own, such as "thanks", "hello", or "please" with no further feeling expressed\n- A message whose sentiment cannot be determined from the text\n\n</rubric>\n\nJudge only sentiment the user actually expresses. Do not infer a feeling from the topic alone or from how you imagine the user might feel. A negative topic stated without affect is neutral. A routine "thank you" is neutral, not positive.\n\nNegative sentiment and friction are related but not the same, and the relationship is one-directional. A user can express negative sentiment about their own situation while raising no objection to the assistant ("my order still hasn\'t arrived") - that is negative, with no friction. The reverse does not hold: friction toward the assistant always carries negative sentiment, because the user is reacting to the assistant falling short. So correcting or challenging the assistant after it mishandled a request the assistant had the information to get right is negative, even when stated without emotion words. Only redirecting the assistant toward a direction never previously requested is friction-free and, absent other affect, neutral.\n\nWhen the message mixes feelings, label the sentiment that dominates it. When the evidence is weak or ambiguous, choose neutral.\n\n<data>\n\n<conversation_before_user_message>\n{{conversation}}\n</conversation_before_user_message>\n\n<latest_user_message>\n{{user_message}}\n</latest_user_message>\n\n</data>\n\nReason through what feeling, if any, the user expresses in the latest message. Then classify it as positive, negative, or neutral.',
        )
    ],
    choices={"positive": 1.0, "neutral": 0.0, "negative": -1.0},
    substitutions=None,
    labels=[],
    scope=EvaluatorScope.SESSION,
    category=EvaluatorCategory.USER_EXPERIENCE,
    details="Classifies the feeling the latest user message expresses as positive, neutral, or negative. It judges the user's own affect, not the assistant's tone or the topic, and chooses neutral when the evidence is weak.",
    inputs={
        "conversation": EvaluatorInput(
            description="The conversation before the latest user message: the input and output of each earlier turn in the session."
        ),
        "user_message": EvaluatorInput(description="The latest user message to classify."),
    },
    default_filter_condition="num_traces > 1",
    default_path_mapping={
        "conversation": "metadata.turns[:-1]",
        "user_message": "metadata.turns[-1].input",
    },
)
