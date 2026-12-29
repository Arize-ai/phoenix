import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import {
  createMemoryRouter,
  MemoryRouter,
  RouterProvider,
  useLocation,
} from "react-router";

import { useEvaluationResultSelection } from "@phoenix/pages/project/evaluators/useEvaluationResultSelection";

const OUTPUTS = [
  { name: "judge.accuracy", config: undefined },
  { name: "judge.tone", config: undefined },
];

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
});

function SelectionProbe() {
  const selection = useEvaluationResultSelection(OUTPUTS);
  const { search } = useLocation();
  return (
    <>
      <output
        data-output={selection.resultAnnotation.name}
        data-label={selection.label}
        data-search={search}
        data-optimistic-label={selection.optimisticLabel}
        data-is-pending={selection.isPending}
      />
      {OUTPUTS.map(({ name }) => (
        <button key={name} onClick={() => selection.selectOutput(name)}>
          {name}
        </button>
      ))}
      <button onClick={() => selection.selectLabel("rude")}>rude</button>
      <button onClick={() => selection.selectLabel(null)}>all</button>
    </>
  );
}

async function renderAt(search: string) {
  await act(async () => {
    root.render(
      <MemoryRouter initialEntries={[`/evaluations${search}`]}>
        <SelectionProbe />
      </MemoryRouter>
    );
  });
}

function getProgress() {
  const { label, optimisticLabel, isPending } =
    container.querySelector("output")!.dataset;
  return { label, optimisticLabel, isPending };
}

function getSelected() {
  const { output, label, search } = container.querySelector("output")!.dataset;
  return { output, label, search };
}

async function choose(name: string) {
  const button = [...container.querySelectorAll("button")].find(
    ({ textContent }) => textContent === name
  );
  await act(async () => button!.click());
  return getSelected().search;
}

describe("useEvaluationResultSelection", () => {
  it.each([
    { search: "", output: "judge.accuracy", label: undefined },
    {
      search: "?evaluationOutput=judge.tone&evaluationLabel=rude",
      output: "judge.tone",
      label: "rude",
    },
    {
      search: "?evaluationOutput=judge.removed&evaluationLabel=rude",
      output: "judge.accuracy",
      label: undefined,
    },
  ])("reads $output and $label from '$search'", async (selected) => {
    await renderAt(selected.search);

    expect(getSelected()).toEqual(selected);
  });

  it("saves the output a label belongs to", async () => {
    await renderAt("?timeRangeKey=7d");

    expect(await choose("rude")).toBe(
      "?timeRangeKey=7d&evaluationOutput=judge.accuracy&evaluationLabel=rude"
    );
    expect(await choose("all")).toBe(
      "?timeRangeKey=7d&evaluationOutput=judge.accuracy"
    );
  });

  it("clears the label only when another output is chosen", async () => {
    const search = "?evaluationOutput=judge.accuracy&evaluationLabel=wrong";
    await renderAt(search);

    expect(await choose("judge.accuracy")).toBe(search);
    expect(await choose("judge.tone")).toBe("?evaluationOutput=judge.tone");
  });

  it("shows a chosen label while its evaluations load", async () => {
    let finishLoading = () => {};
    const evaluations = new Promise<null>((resolve) => {
      finishLoading = () => resolve(null);
    });
    const router = createMemoryRouter(
      [
        {
          id: "evaluations",
          path: "/evaluations",
          element: <SelectionProbe />,
          loader: () => evaluations,
        },
      ],
      {
        initialEntries: ["/evaluations"],
        hydrationData: { loaderData: { evaluations: null } },
      }
    );
    await act(async () => root.render(<RouterProvider router={router} />));

    await choose("rude");
    expect(getProgress()).toEqual({
      label: undefined,
      optimisticLabel: "rude",
      isPending: "true",
    });

    await act(async () => finishLoading());
    expect(getProgress()).toEqual({
      label: "rude",
      optimisticLabel: "rude",
      isPending: "false",
    });
  });
});
