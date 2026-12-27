import { Navigate, Outlet, useLocation } from 'react-router'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { useAuth } from './auth-context'
import { AuthLayout } from './auth-layout'

export function RequireAuth() {
  const { status, retry } = useAuth()
  const { pathname } = useLocation()

  if (status === 'checking') {
    return (
      <p role="status" className="flex min-h-dvh items-center justify-center text-muted-foreground">
        Opening BizLedger
      </p>
    )
  }
  if (status === 'offline') {
    return (
      <AuthLayout title="BizLedger is not reachable">
        <Notice tone="problem">
          The server did not answer. Check that the backend and database are running.
        </Notice>
        <Button onClick={retry}>Try again</Button>
      </AuthLayout>
    )
  }
  if (status === 'signed-out') return <Navigate to="/login" replace state={{ from: pathname }} />
  return <Outlet />
}
