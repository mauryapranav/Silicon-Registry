'use client';
export default function ErrorPage({reset}: {reset: () => void}) {
  return <section className="intro"><h1>Couldn’t load the registry</h1><p>The backend may be starting or temporarily unavailable.</p><button onClick={reset}>Try again</button></section>;
}
