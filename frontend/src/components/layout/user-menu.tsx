import { CircleUserRoundIcon, KeyRoundIcon, LogOutIcon } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { useAuth, useUser } from '@/features/auth/auth-context'
import { errorMessage } from '@/lib/api'

export function UserMenu() {
  const user = useUser()
  const { signOut } = useAuth()
  const [problem, setProblem] = useState<string | null>(null)

  async function leave() {
    try {
      await signOut()
    } catch (error) {
      // Saying nothing would let someone walk away still signed in.
      setProblem(errorMessage(error))
    }
  }

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="ghost" className="px-2" aria-label="User menu">
            <CircleUserRoundIcon className="size-5 text-olive" />
            <span className="hidden max-w-40 truncate sm:inline">{user.full_name}</span>
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuLabel>
            <span className="block text-sm font-medium text-foreground">{user.full_name}</span>
            {user.email}
          </DropdownMenuLabel>
          <DropdownMenuSeparator />
          <DropdownMenuItem asChild>
            <Link to="/account">
              <KeyRoundIcon />
              Change password
            </Link>
          </DropdownMenuItem>
          <DropdownMenuItem onSelect={leave}>
            <LogOutIcon />
            Sign out
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <Dialog open={problem !== null} onClose={() => setProblem(null)} title="You are still signed in">
        <Notice tone="problem">{problem}</Notice>
        <Button onClick={leave}>Try signing out again</Button>
      </Dialog>
    </>
  )
}
