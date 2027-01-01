import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { z } from 'zod'
import { api, ApiError, apiVoid, setAccessToken, setRefreshHandler } from '@/lib/api'
import { AuthContext, userSchema, type NewAccount, type User } from './auth-context'

const signInSchema = z.object({ access_token: z.string(), user: userSchema })
const registeredSchema = signInSchema.extend({ recovery_code: z.string() })

type State = { status: 'checking' | 'signed-in' | 'signed-out' | 'offline'; user: User | null }

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [state, setState] = useState<State>({ status: 'checking', user: null })

  const accept = useCallback((result: z.infer<typeof signInSchema>) => {
    setAccessToken(result.access_token)
    setState({ status: 'signed-in', user: result.user })
  }, [])

  const forget = useCallback(() => {
    setAccessToken(null)
    // The next person on this computer must not see what the last one loaded.
    queryClient.clear()
    setState({ status: 'signed-out', user: null })
  }, [queryClient])

  const refresh = useCallback(async () => {
    try {
      accept(await api('/auth/refresh', signInSchema, { method: 'POST', anonymous: true }))
      return true
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        forget()
      } else {
        // A server problem is not a sign-out. Keep whatever is on screen.
        setState((old) => (old.status === 'checking' ? { status: 'offline', user: null } : old))
      }
      return false
    }
  }, [accept, forget])

  useEffect(() => {
    setRefreshHandler(refresh)
    // oxlint-disable-next-line react/set-state-in-effect -- state changes only after the reply
    void refresh()
  }, [refresh])

  const value = useMemo(
    () => ({
      ...state,
      async signIn(email: string, password: string) {
        const body = { email, password }
        const result = await api('/auth/login', signInSchema, {
          method: 'POST',
          body,
          anonymous: true,
        })
        queryClient.clear()
        accept(result)
      },
      async register(account: NewAccount) {
        const result = await api('/auth/register', registeredSchema, {
          method: 'POST',
          body: account,
          anonymous: true,
        })
        return {
          recoveryCode: result.recovery_code,
          enter() {
            queryClient.clear()
            accept(result)
          },
        }
      },
      reloadUser: refresh,
      async signOut() {
        await apiVoid('/auth/logout', { method: 'POST', anonymous: true })
        forget()
      },
      retry() {
        setState({ status: 'checking', user: null })
        void refresh()
      },
    }),
    [state, accept, forget, refresh, queryClient],
  )

  return <AuthContext value={value}>{children}</AuthContext>
}
