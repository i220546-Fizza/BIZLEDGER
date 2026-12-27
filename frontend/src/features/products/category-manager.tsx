import { useState, type FormEvent } from 'react'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { errorMessage } from '@/lib/api'
import { useDeleteCategory, useSaveCategory, type Category } from './use-products'

export function CategoryManager({
  companyId,
  categories,
}: {
  companyId: string
  categories: Category[]
}) {
  const save = useSaveCategory(companyId)
  const remove = useDeleteCategory(companyId)
  const [newName, setNewName] = useState('')
  const problem = save.error ?? remove.error

  function rename(id: string, name: string) {
    remove.reset()
    save.mutate({ id, name })
  }

  function add(event: FormEvent) {
    event.preventDefault()
    remove.reset()
    save.mutate({ name: newName }, { onSuccess: () => setNewName('') })
  }

  return (
    <>
      {problem && <Notice tone="problem">{errorMessage(problem)}</Notice>}
      <ul className="space-y-2">
        {categories.map((category) => (
          <CategoryRow
            // A new name from the server resets the text in the row.
            key={`${category.id} ${category.name}`}
            category={category}
            onRename={(name) => rename(category.id, name)}
            onDelete={() => {
              save.reset()
              remove.mutate(category.id)
            }}
          />
        ))}
      </ul>
      {categories.length === 0 && (
        <p className="text-sm text-muted-foreground">No categories yet</p>
      )}
      <form onSubmit={add} className="mt-5 flex gap-2 border-t pt-5">
        <Input
          aria-label="New category"
          placeholder="New category"
          maxLength={100}
          value={newName}
          onChange={(event) => setNewName(event.target.value)}
        />
        <Button type="submit" disabled={!newName.trim() || save.isPending}>
          Add
        </Button>
      </form>
    </>
  )
}

function CategoryRow({
  category,
  onRename,
  onDelete,
}: {
  category: Category
  onRename: (name: string) => void
  onDelete: () => void
}) {
  const [name, setName] = useState(category.name)
  const changed = name.trim() !== '' && name.trim() !== category.name

  return (
    <li>
      <form
        className="flex gap-2"
        onSubmit={(event) => {
          event.preventDefault()
          if (changed) onRename(name.trim())
        }}
      >
        <Input
          aria-label={`Name of ${category.name}`}
          maxLength={100}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        {changed ? (
          <Button type="submit" variant="outline">
            Save
          </Button>
        ) : (
          <Button variant="ghost" aria-label={`Delete ${category.name}`} onClick={onDelete}>
            Delete
          </Button>
        )}
      </form>
    </li>
  )
}
