"use client";

export default function ErrorPage({ reset }: { reset: () => void }) {
  return <div className="wrap py-24 text-center"><h1>Something went wrong</h1><p className="my-4">Please try again in a moment.</p><button className="btn" onClick={reset}>Retry</button></div>;
}
