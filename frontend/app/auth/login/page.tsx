// Legacy /auth/login route redirecting visitors cleanly to the Module 7 /login screen.
import { redirect } from "next/navigation";

export default function LegacyAuthLoginRedirect() {
  redirect("/login");
}
