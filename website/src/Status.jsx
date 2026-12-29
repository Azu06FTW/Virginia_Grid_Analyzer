export default function Status({ failed }) {
  if (failed) return <p role="alert">The data could not be loaded. Please try again later.</p>
  return <p>Loading…</p>
}
