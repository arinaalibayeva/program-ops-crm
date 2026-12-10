// Small first-steps memory for the Get started checklist, kept in this browser.

const key = (cohortId: string) => `program-ops-crm:reviewed-requirements:${cohortId}`;

/** Whether someone has opened the Requirements page for this cohort in this browser. */
export function hasReviewedRequirements(cohortId: string): boolean {
  try {
    return localStorage.getItem(key(cohortId)) === "1";
  } catch {
    return false;
  }
}

export function markRequirementsReviewed(cohortId: string): void {
  try {
    localStorage.setItem(key(cohortId), "1");
  } catch {
    // Storage unavailable: the step just stays open.
  }
}
