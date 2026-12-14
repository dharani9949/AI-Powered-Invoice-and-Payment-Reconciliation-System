import { useCallback, useEffect, useState } from 'react'
import { extractErrorMessage } from '../services/api'

export function useAsync(asyncFn, immediate = true) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(immediate)
  const [error, setError] = useState(null)

  const execute = useCallback(
    async (...args) => {
      setLoading(true)
      setError(null)
      try {
        const result = await asyncFn(...args)
        setData(result)
        return result
      } catch (err) {
        setError(extractErrorMessage(err))
        throw err
      } finally {
        setLoading(false)
      }
    },
    [asyncFn],
  )

  useEffect(() => {
    if (immediate) {
      execute().catch(() => {})
    }
  }, [immediate, execute])

  return { data, loading, error, execute, setData }
}
