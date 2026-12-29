import strawberry


@strawberry.input(
    description=(
        "Match evaluations by the label of one result: the latest annotation under "
        "annotationName, the same result the evaluation returns under that name."
    )
)
class ProjectEvaluatorEvaluationFilter:
    annotation_name: str = strawberry.field(
        description="One of the annotation names the evaluator writes its results under."
    )
    label: str = strawberry.field(description="The exact label to match.")
