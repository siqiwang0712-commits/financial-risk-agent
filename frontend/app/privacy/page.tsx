export default function Privacy() {
  return (
    <article className="wrap content">
      <h1>Privacy</h1>
      <p>
        We store a username, a password hash, a recovery-code hash, session
        records, watched tickers and your assessments. No email is required.
        Saved reports include public filing excerpts and provider usage.
        Completed records stay until you delete them or close your account.
        Unfinished jobs expire after seven days on your next visit.
      </p>
      <p>
        We send a company query to the SEC and selected public excerpts to the
        model provider you choose. Your key is used for the current request.
        Optional reuse keeps it in the page until cleared or closed. The hosting
        and model providers may retain operational records under their own
        policies.
      </p>
      <p>
        Export your data or delete your account in Settings. Keep recovery codes
        private. This preview is for public company data only.
      </p>
    </article>
  );
}
