import { getBindingAnnotationName } from "../bindingAnnotationNames";

describe("getBindingAnnotationName", () => {
  it("uses the binding name for a single output", () => {
    expect(
      getBindingAnnotationName({
        bindingName: "judge",
        outputName: "q",
        outputCount: 1,
      })
    ).toBe("judge");
  });

  it("uses the binding name when no output is declared", () => {
    expect(
      getBindingAnnotationName({
        bindingName: "judge",
        outputName: "",
        outputCount: 0,
      })
    ).toBe("judge");
  });

  it("qualifies the name with the output for several outputs", () => {
    expect(
      getBindingAnnotationName({
        bindingName: "judge",
        outputName: "q",
        outputCount: 2,
      })
    ).toBe("judge.q");
  });
});
