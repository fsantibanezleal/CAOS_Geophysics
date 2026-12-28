import { basename, dirname, isAbsolute, relative, sep, resolve } from "node:path";

function isOutside(parent: string, candidate: string): boolean {
  const rel = relative(resolve(parent), resolve(candidate));
  return rel === ".." || rel.startsWith(`..${sep}`) || isAbsolute(rel);
}

export function assertExternalQaEvidence(checkout: string, evidence: string): void {
  if (!isAbsolute(evidence) || !isOutside(checkout, evidence)) {
    throw new Error("Playwright evidence must be stored outside the product checkout");
  }
}

export function assertDisposableQaDatabase(checkout: string, evidence: string, database: string): void {
  if (!isAbsolute(database) || !isOutside(checkout, database)
      || dirname(resolve(database)) !== resolve(dirname(evidence))
      || !/^local-account-test-db-[0-9a-f-]{36}$/.test(basename(resolve(database)))) {
    throw new Error("The disposable local-account test DB must be the exact generated external sibling of the evidence directory");
  }
}
