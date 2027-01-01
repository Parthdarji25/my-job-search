import { api } from "./api";
import { clearDrafts } from "./drafts";
import { toast } from "./toast";

export async function signOut() {
  try {
    await api.POST("/api/auth/sign-out");
  } catch {
    toast("We could not sign you out. Check your connection and try again.", { tone: "error" });
    return;
  }
  clearDrafts();
  location.assign("/sign-in");
}
