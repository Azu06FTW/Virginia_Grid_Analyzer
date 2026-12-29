import { useEffect, useState } from 'react'

/** Loads one result file. Returns the result once it is here, or failed if it could not be loaded. */
export function useResult(name) {
  const [state, setState] = useState({ result: null, failed: false })

  useEffect(() => {
    const controller = new AbortController()
    fetch(`${import.meta.env.BASE_URL}data/${name}`, { signal: controller.signal })
      .then((reply) => {
        if (!reply.ok) throw new Error(`HTTP ${reply.status}`)
        return reply.json()
      })
      .then((result) => setState({ result, failed: false }))
      .catch(() => {
        if (!controller.signal.aborted) setState({ result: null, failed: true })
      })
    return () => controller.abort() // The visitor went to another page
  }, [name])

  return state
}
