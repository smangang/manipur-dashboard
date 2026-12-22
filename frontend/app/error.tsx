"use client";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <>
      <h1 className="text-3xl font-semibold">This page could not load</h1>
      <p className="mt-4 max-w-prose">
        The portal could not read its own data just now. Nothing is wrong with your device.
      </p>
      <button onClick={reset} className="mt-6 min-h-11 bg-moss px-5 font-semibold text-white">
        Try again
      </button>
    </>
  );
}
