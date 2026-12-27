import { DownloadIcon, ExternalLinkIcon, PrinterIcon } from 'lucide-react'
import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { apiBlob, errorMessage } from '@/lib/api'

const KEEP_MS = 5 * 60_000

/** View, print and download one PDF. */
export function DocumentButtons({ path, fileName }: { path: string; fileName: string }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function withPdf(show: (url: string) => void) {
    setBusy(true)
    setError(null)
    try {
      const url = URL.createObjectURL(await apiBlob(path))
      setTimeout(() => URL.revokeObjectURL(url), KEEP_MS)
      show(url)
    } catch (cause) {
      setError(cause)
      return false
    } finally {
      setBusy(false)
    }
    return true
  }

  async function view() {
    // Opened before the request: browsers block a tab that a click did not open directly.
    const tab = window.open('', '_blank')
    const ok = await withPdf((url) => {
      if (tab) tab.location.href = url
      else download(url, fileName)
    })
    if (!ok) tab?.close()
  }

  return (
    <div>
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" size="sm" disabled={busy} onClick={view}>
          <ExternalLinkIcon />
          View PDF
        </Button>
        <Button variant="outline" size="sm" disabled={busy} onClick={() => withPdf(print)}>
          <PrinterIcon />
          Print
        </Button>
        <Button
          variant="outline"
          size="sm"
          disabled={busy}
          onClick={() => withPdf((url) => download(url, fileName))}
        >
          <DownloadIcon />
          Download
        </Button>
      </div>
      {error !== null && (
        <p role="alert" className="mt-1 text-sm text-destructive">
          {errorMessage(error)}
        </p>
      )}
    </div>
  )
}

function download(url: string, fileName: string) {
  const link = document.createElement('a')
  link.href = url
  link.download = `${fileName.replace(/[^\w-]/g, '-')}.pdf`
  link.click()
}

function print(url: string) {
  const frame = document.createElement('iframe')
  frame.style.cssText = 'position:fixed;width:0;height:0;border:0'
  frame.title = 'Document to print'
  frame.onload = () => frame.contentWindow?.print()
  frame.src = url
  document.body.append(frame)
  // The frame has to stay while the print window is open.
  setTimeout(() => frame.remove(), KEEP_MS)
}
