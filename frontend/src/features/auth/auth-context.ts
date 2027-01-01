import { createContext, useContext } from 'react'
import { z } from 'zod'

export const userSchema = z.object({
  id: z.uuid(),
  email: z.string(),
  full_name: z.string(),
  is_super_admin: z.boolean(),
  has_recovery_code: z.boolean(),
})

export type User = z.infer<typeof userSchema>

export type NewAccount = { full_name: string; email: string; password: string }

type Auth = {
  /** 'offline' means the server could not be asked, so sign-in state is unknown. */
  status: 'checking' | 'signed-in' | 'signed-out' | 'offline'
  user: User | null
  signIn: (email: string, password: string) => Promise<void>
  /**
   * Creates an account. The app opens only when `enter` is called, so that the
   * recovery code can be shown first.
   */
  register: (account: NewAccount) => Promise<{ recoveryCode: string; enter: () => void }>
  reloadUser: () => Promise<unknown>
  signOut: () => Promise<void>
  retry: () => void
}

export const AuthContext = createContext<Auth | null>(null)

export function useAuth() {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('useAuth needs an AuthProvider above it')
  return auth
}

/** The signed-in user, for screens that are only shown after sign-in. */
export function useUser(): User {
  const { user } = useAuth()
  if (!user) throw new Error('useUser needs a signed-in user')
  return user
}
