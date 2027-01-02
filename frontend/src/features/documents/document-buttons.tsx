import { DownloadIcon, ExternalLinkIcon, PrinterIcon } from 'lucide-react'
import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { NativeSelect } from '@/components/ui/input'
import { apiBlob, errorMessage } from '@/lib/api'
import { download } from '@/lib/files'
import { PAPERS, usePaper, type Paper } from './use-paper'

const KEEP_MS = 5 * 60_000

/** View, print and download one PDF, on A4 or A5. */
export function DocumentButtons({ path, fileName }: { path: string; fileName: string }) {
  const [paper, setPaper] = usePaper()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)

  const saveAs = paper === 'A4' ? fileName : `${fileName}-${paper}`

  async function withPdf(show: (url: string) => void) {
    setBusy(true)
    setError(null)
    try {
      const url = URL.createObjectURL(await apiBlob(`${path}?paper=${paper}`))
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
      else download(url, saveAs)
    })
    if (!ok) tab?.close()
  }

  return (
    <div>
      <div className="flex flex-wrap gap-2">
        <NativeSelect
          aria-label="Paper size"
          className="h-8 w-auto"
          value={paper}
          disabled={busy}
          onChange={(event) => setPaper(event.target.value as Paper)}
        >
          {PAPERS.map((size) => (
            <option key={size}>{size}</option>
          ))}
        </NativeSelect>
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
          onClick={() => withPdf((url) => download(url, saveAs))}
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
