import type { Metadata } from "next";

import { Part, Points, TextPage } from "@/components/text-page";

export const metadata: Metadata = { title: "Privacy", description: "What this site stores about you and who can see it.", alternates: { canonical: "/privacy" } };

export default function Page() {
  return (
    <TextPage title="Privacy" draft intro="This page says what the app stores, why, and how to remove it.">
      <Part title="Without an account">
        <p>You can search jobs without signing in. We set no advertising or tracking cookies. Our host sees your IP address, and we use it only to limit how often one address can ask.</p>
      </Part>
      <Part title="With an account">
        <p>We store what you enter and what sign-in gives us:</p>
        <Points
          items={[
            "Your name and email from Google or GitHub. We never see your password.",
            "Your profile: target roles, places, skills and timezone.",
            "Your applications, notes, contacts, interviews and questions.",
            "Your resumes: the file you upload and the text we read from it, at most 5 files.",
            "What AI answered and suggested, for 90 days.",
            "One cookie that keeps you signed in for up to 30 days.",
          ]}
        />
        <p>Only you can see this. We do not sell it or use it for advertising.</p>
      </Part>
      <Part title="When you use AI">
        <p>AI writes only when you ask for it. Then our server sends what the task needs, such as resume lines, a job description, or an email you pasted.</p>
        <Points
          items={[
            "Your name, email, phone number, address and links are removed first.",
            "Notes and contacts are never sent.",
            "To rank jobs for you, your headline, roles, places and skills go to Cloudflare when they change.",
            "Personal text goes only to Groq and Cloudflare. Their terms do not let them train models on it.",
            "Google Gemini gets public job listings only.",
            "Emails you paste and messages to the assistant are kept only until the task ends. The chat is gone when you reload the page.",
          ]}
        />
      </Part>
      <Part title="On your device">
        <p>The browser keeps a draft of a form you have not saved, and small display choices. Signing out removes the drafts.</p>
      </Part>
      <Part title="Who processes it for us">
        <p>The site runs on Vercel, the server on Render and the database on Neon. They store or pass on the data to run the service. Groq and Cloudflare run the AI models.</p>
        <p>GitHub stores the encrypted backups. The key that opens them is not there.</p>
        <p>When a page or the server breaks, we send Sentry the kind of error and the place in our code. We never send what you wrote or who you are.</p>
      </Part>
      <Part title="Your choices">
        <Points
          items={[
            "Download everything in Settings, as one file.",
            "Delete your account in Settings. All your data is removed from the database at once.",
            "Every night we save an encrypted backup and keep it for 7 days. So what you delete is gone from the last backup a week later.",
            "An application you delete is hidden at once and removed for good after 30 days.",
            "Turn off the calendar link in Settings at any time.",
          ]}
        />
      </Part>
    </TextPage>
  );
}
