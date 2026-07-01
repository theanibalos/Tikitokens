import { useEffect } from 'react'

const SSE_EVENT = 'tikitokens:update'

export function dispatchRefresh() {
  window.dispatchEvent(new CustomEvent(SSE_EVENT))
}

export function useSSERefresh(onRefresh: () => void) {
  useEffect(() => {
    window.addEventListener(SSE_EVENT, onRefresh)
    return () => window.removeEventListener(SSE_EVENT, onRefresh)
  }, [onRefresh])
}

export function useSSE() {
  useEffect(() => {
    let es: EventSource
    let retryTimer: ReturnType<typeof setTimeout>

    function connect() {
      es = new EventSource('http://localhost:5000/api/events')
      es.onmessage = () => dispatchRefresh()
      es.onerror = () => {
        es.close()
        retryTimer = setTimeout(connect, 5000)
      }
    }

    connect()
    return () => {
      es?.close()
      clearTimeout(retryTimer)
    }
  }, [])
}
