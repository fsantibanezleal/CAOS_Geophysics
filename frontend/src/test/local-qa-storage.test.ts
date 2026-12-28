import { describe, expect, it } from "vitest";
import { assertDisposableQaDatabase, assertExternalQaEvidence } from "../../e2e/local-qa-storage";

const checkout = "D:/product/CAOS_Geophysics";
const evidence = "D:/private/geophysics/validation/local-account";
const database = "D:/private/geophysics/validation/local-account-test-db-12345678-1234-4234-8234-123456789012";

describe("adversarial: isolated local-account QA storage", () => {
  it("accepts only external evidence and its exact disposable sibling", () => {
    expect(() => assertExternalQaEvidence(checkout, evidence)).not.toThrow();
    expect(() => assertDisposableQaDatabase(checkout, evidence, database)).not.toThrow();
  });

  it("adversarial: refuses evidence and databases inside the checkout", () => {
    expect(() => assertExternalQaEvidence(checkout, `${checkout}/data/raw/evidence`)).toThrow(/outside/);
    expect(() => assertDisposableQaDatabase(checkout, evidence, `${checkout}/data/raw/qa`)).toThrow(/external/);
  });

  it("adversarial: refuses a database outside the evidence sibling or with a broad deletion name", () => {
    expect(() => assertDisposableQaDatabase(checkout, evidence, "D:/private/other/local-account-test-db-12345678-1234-4234-8234-123456789012")).toThrow(/exact generated/);
    expect(() => assertDisposableQaDatabase(checkout, evidence, "D:/private/geophysics/validation/data")).toThrow(/exact generated/);
  });
});
