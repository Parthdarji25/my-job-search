const PREFIX = "jobpilot:draft:";

/** Drafts are kept per user in this browser, and removed on save and on sign-out. */
export function readDraft<T>(userId: string, form: string): Partial<T> | null {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(`${PREFIX}${userId}:${form}`) ?? "null");
    return value && typeof value === "object" ? (value as Partial<T>) : null;
  } catch {
    return null;
  }
}

export function saveDraft(userId: string, form: string, value: object | null) {
  const key = `${PREFIX}${userId}:${form}`;
  try {
    if (value) localStorage.setItem(key, JSON.stringify(value));
    else localStorage.removeItem(key);
  } catch {
    // Storage can be full or blocked. The form still works without a draft.
  }
}

export function clearDrafts() {
  try {
    Object.keys(localStorage)
      .filter((key) => key.startsWith(PREFIX))
      .forEach((key) => localStorage.removeItem(key));
  } catch {
    // Nothing was stored.
  }
}
