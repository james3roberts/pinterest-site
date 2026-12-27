export default function Privacy() {
  return (
    <article className="mx-auto max-w-4xl px-6 py-16">
      <p className="font-semibold uppercase tracking-widest text-orange-600">
        JRC Finds
      </p>
      <h1 className="mt-3 text-4xl font-bold tracking-tight">Privacy Policy</h1>
      <p className="mt-4 text-sm text-stone-500">Effective date: December 6, 2026</p>

      <div className="mt-10 space-y-8 text-base leading-7 text-stone-700">
        <section>
          <h2 className="text-xl font-bold text-stone-900">1. About this policy</h2>
          <p className="mt-3">
            This Privacy Policy explains how JRC ("we," "us," or "our") handles
            information when you visit the JRC Finds website or when JRC
            uses Pinterest's authorized developer services for its internal
            research and content-planning tools.
          </p>
        </section>

        <section>
          <h2 className="text-xl font-bold text-stone-900">2. Information collected through this website</h2>
          <p className="mt-3">
            You can browse the public JRC Finds website without creating an account. The
            site may retrieve public market and product-discovery content from
            our database provider, Supabase. The site does not ask ordinary
            visitors to submit personal information to browse public content.
          </p>
          <p className="mt-3">
            If you use a JRC administrative or account feature, authentication
            information is processed by Supabase to verify access. Those
            features are intended for authorized JRC operators, not general
            website visitors.
          </p>
          <p className="mt-3">
            Our website hosting and infrastructure providers may process
            standard technical information needed to deliver and secure the
            site, such as IP address, browser and device information, request
            timestamps, and error or security logs. We do not use this policy
            to claim that every infrastructure provider retains no such logs;
            their own privacy policies also apply.
          </p>
        </section>

        <section>
          <h2 className="text-xl font-bold text-stone-900">3. Pinterest API and JRC research tools</h2>
          <p className="mt-3">
            JRC may use Pinterest's official API, subject to Pinterest's
            approval and applicable developer terms, to retrieve permitted
            trend and product-category information for internal research,
            reporting, product discovery, and content planning.
          </p>
          <p className="mt-3">
            When the account owner grants permission through Pinterest's OAuth
            sign-in, JRC may also create boards and publish Pins on that account.
            JRC never asks for or stores a Pinterest password.
          </p>
          <p className="mt-3">
            JRC Market Hunter is designed to use authorized API data and does
            not scrape Pinterest pages or access other Pinners' private Pins
            or Boards. API information is used to evaluate market and content
            opportunities. It is not sold as personal data or used to identify
            individual Pinners.
          </p>
          <p className="mt-3">
            Pinterest credentials and API secrets are intended to be stored
            in restricted server-side or local environment configuration, not
            in public website code. We do not intentionally publish API
            credentials.
          </p>
          <p className="mt-3">
            Pinterest's own privacy policy and developer terms govern
            Pinterest's processing of information on its services.
          </p>
        </section>

        <section>
          <h2 className="text-xl font-bold text-stone-900">4. Cookies and similar technologies</h2>
          <p className="mt-3">
            The public reading experience is not designed to require a visitor
            account. Authentication features may use browser storage or
            similar technologies to maintain an authorized administrative
            session. Hosting, security, or third-party services may also use
            technologies necessary to operate their services.
          </p>
        </section>

        <section>
          <h2 className="text-xl font-bold text-stone-900">5. Affiliate links and third-party websites</h2>
          <p className="mt-3">
            Some product references may eventually contain affiliate links when an eligible program has approved JRC and the required disclosures are displayed. If you follow a link to a
            retailer or another third-party website, that website's privacy
            policy and terms apply to your activity there. A retailer may use
            cookies or other tracking technologies to attribute a purchase.
            JRC does not control the privacy practices of third parties.
          </p>
        </section>

        <section>
          <h2 className="text-xl font-bold text-stone-900">6. How information is used</h2>
          <p className="mt-3">Information described in this policy may be used to:</p>
          <ul className="mt-3 list-disc space-y-2 pl-6">
            <li>Operate, maintain, and secure the website and its administrative features.</li>
            <li>Display public product-discovery information and related market categories.</li>
            <li>Conduct internal product, market, and Pinterest trend research.</li>
            <li>Improve content planning, reporting, and the reliability of JRC tools.</li>
            <li>Meet legal obligations and protect the rights and security of JRC and others.</li>
          </ul>
        </section>

        <section>
          <h2 className="text-xl font-bold text-stone-900">7. Sharing and retention</h2>
          <p className="mt-3">
            JRC does not sell personal information. Information may be
            processed by service providers that help host the website,
            maintain the database, authenticate authorized users, or provide
            permitted API services. We seek to limit access to information to
            what is reasonably needed for these purposes.
          </p>
          <p className="mt-3">
            Information is retained for as long as reasonably necessary for
            the purposes described above, including operational, security,
            recordkeeping, and legal needs.
          </p>
        </section>

        <section>
          <h2 className="text-xl font-bold text-stone-900">8. Your choices and privacy requests</h2>
          <p className="mt-3">
            You can choose not to use administrative features and can control
            cookies and site data through your browser settings. Depending on
            where you live, you may have additional privacy rights, including
            rights to request access to, correction of, or deletion of certain
            personal information, subject to applicable law.
          </p>
        </section>

        <section>
          <h2 className="text-xl font-bold text-stone-900">9. Children's privacy</h2>
          <p className="mt-3">
            This website and JRC's research tools are not directed to children
            under 13, and JRC does not knowingly seek to collect personal
            information from children under 13.
          </p>
        </section>

        <section>
          <h2 className="text-xl font-bold text-stone-900">10. Changes to this policy</h2>
          <p className="mt-3">
            We may update this policy as the website and JRC services change.
            The effective date at the top of this page indicates when this
            version was last updated. Material changes will be reflected here.
          </p>
        </section>

        <section>
          <h2 className="text-xl font-bold text-stone-900">11. Contact</h2>
          <p className="mt-3">
            For privacy questions or requests, contact JRC through the contact
            channel provided with the JRC business website or the business
            contact information supplied directly by JRC.
          </p>
        </section>
      </div>
    </article>
  );
}
