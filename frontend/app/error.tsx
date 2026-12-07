"use client";
import Link from "next/link";
export default function ErrorView({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="wrap section" role="alert">
      <h1>This view could not load</h1>
      <p>
        Try again or return to the <Link href="/">overview</Link>.
      </p>
      {error.digest && (
        <p>
          Reference <code>{error.digest}</code>
        </p>
      )}
      <button onClick={reset}>Try again</button>
    </div>
  );
}
