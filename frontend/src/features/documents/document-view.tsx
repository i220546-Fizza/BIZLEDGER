import type { ReactNode } from 'react'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { formatMoney, formatQuantity, isZero } from '@/lib/money'
import { TotalsList } from './totals-list'
import type { DocumentContent } from './use-documents'

/** Buyer, dates, items and totals, as they are printed. */
export function DocumentView({
  content,
  facts,
  footer,
}: {
  content: DocumentContent
  /** Dates, terms and references. Empty ones are left out. */
  facts: [label: string, value: string | null][]
  footer?: ReactNode
}) {
  const isTaxed = content.kind === 'sales_tax'
  return (
    <div className="rounded-lg border">
      <div className="grid gap-6 p-5 sm:grid-cols-2">
        <div className="text-sm">
          <h2 className="mb-1 text-muted-foreground">Buyer</h2>
          <p className="font-medium">{content.buyer.name}</p>
          <p className="whitespace-pre-line">{content.buyer.address}</p>
          {content.buyer.ntn && <p>NTN {content.buyer.ntn}</p>}
          {content.buyer.strn && <p>STRN {content.buyer.strn}</p>}
        </div>
        <dl className="grid grid-cols-[auto_1fr] content-start gap-x-6 gap-y-1 text-sm">
          {facts.map(
            ([label, value]) =>
              value && (
                <div key={label} className="contents">
                  <dt className="text-muted-foreground">{label}</dt>
                  <dd>{value}</dd>
                </div>
              ),
          )}
        </dl>
      </div>
      <div className="border-y">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="text-right">Quantity</TableHead>
              <TableHead>Description</TableHead>
              <TableHead className="text-right">Unit price</TableHead>
              {isTaxed && <TableHead className="text-right">Excluding tax</TableHead>}
              {isTaxed && <TableHead className="text-right">Sales tax</TableHead>}
              <TableHead className="text-right">{isTaxed ? 'Including tax' : 'Amount'}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {content.items.map((item) => (
              <TableRow key={item.id} className="align-top tabular-nums">
                <TableCell className="text-right whitespace-nowrap">
                  {formatQuantity(item.quantity)} {item.unit}
                </TableCell>
                <TableCell className="min-w-56">
                  <span className="whitespace-pre-line">{item.description}</span>
                  {!isZero(item.discount) && (
                    <span className="block text-muted-foreground">
                      Less discount {formatMoney(item.discount)}
                    </span>
                  )}
                </TableCell>
                <TableCell className="text-right">{formatMoney(item.unit_price)}</TableCell>
                {isTaxed && (
                  <TableCell className="text-right">{formatMoney(item.net_amount)}</TableCell>
                )}
                {isTaxed && (
                  <TableCell className="text-right">
                    {formatMoney(item.tax_amount)}
                    <span className="block text-muted-foreground">
                      {formatQuantity(item.tax_rate)}%
                    </span>
                  </TableCell>
                )}
                <TableCell className="text-right">{formatMoney(item.gross_amount)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <div className="grid gap-6 p-5 sm:grid-cols-2">
        <div className="text-sm">
          {content.prices_include_tax && (
            <p className="text-muted-foreground">Unit prices include sales tax.</p>
          )}
          <p className="whitespace-pre-line">{content.notes}</p>
        </div>
        <div>
          <TotalsList totals={content} isTaxed={isTaxed} />
          {footer}
        </div>
      </div>
    </div>
  )
}
