import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import { AuthProvider } from '@/features/auth/auth-provider'
import { ApiError } from '@/lib/api'
import { App } from './App'
import './index.css'

const queryClient = new QueryClient({
  defaultOptions: { queries: {
      staleTime: 30_000,
      // Only a failed connection is worth repeating; a refusal stays a refusal.
      retry: (count, error) => count < 1 && error instanceof ApiError && error.status === 0,
    },
  },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  </StrictMode>,
)
