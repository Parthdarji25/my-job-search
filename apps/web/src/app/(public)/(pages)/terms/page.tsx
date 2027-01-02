import type { Metadata } from "next";

import { Part, TextPage } from "@/components/text-page";

export const metadata: Metadata = { title: "Terms", description: "The rules for using this site.", alternates: { canonical: "/terms" } };

export default function Page() {
  return (
    <TextPage title="Terms" draft intro="These are the rules for using this non-commercial project.">
      <Part title="The service">
        <p>The app helps you find jobs and keep track of your applications. It is free and comes without a guarantee. It runs on free hosting, so the first page after a quiet time can take one or two minutes.</p>
      </Part>
      <Part title="Job listings">
        <p>Listings come from the sources named on the job sources page. Companies can change or close a job at any time, so check the original listing before you apply. We do not take part in hiring and never apply for you.</p>
      </Part>
      <Part title="Your content">
        <p>What you write stays yours. Please add details of other people, such as a recruiter, only as far as you need them for your search.</p>
      </Part>
      <Part title="Fair use">
        <p>Do not try to reach other people&apos;s data, overload the service, or copy the listings in bulk.</p>
      </Part>
      <Part title="Ending">
        <p>You can delete your account at any time in Settings. The project can also end. In that case you will be able to download your data first.</p>
      </Part>
    </TextPage>
  );
}
