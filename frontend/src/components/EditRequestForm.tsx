import { useEffect, useState, type FormEvent } from 'react'
import { ApiError, messageOf } from '../api/client'
import { listCategories, updateRequest } from '../api/requests'
import type { Category, RequestDetail } from '../api/types'

type Props = {
  item: RequestDetail
  onSaved: (item: RequestDetail) => void
  onCancel: () => void
  /** 412: outra pessoa mudou o pedido; recarrega-se para o autor rever. */
  onStale: () => void
}

/** Edição do pedido pelo autor (FR-04, SCRUM-97). Cada gravação cria uma nova versão. */
export default function EditRequestForm({ item, onSaved, onCancel, onStale }: Props) {
  const [categories, setCategories] = useState<Category[]>([])
  const [title, setTitle] = useState(item.title)
  const [description, setDescription] = useState(item.description)
  const [importance, setImportance] = useState(item.importance)
  const [category, setCategory] = useState(String(item.category.id))
  const [tags, setTags] = useState(item.tags.join(', '))
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [problem, setProblem] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    listCategories()
      .then(setCategories)
      .catch(() => setCategories([item.category]))
  }, [item.category])

  async function save(event: FormEvent) {
    event.preventDefault()
    setErrors({})
    setProblem('')
    setSaving(true)
    try {
      onSaved(
        await updateRequest(item.id, {
          version: item.version,
          title,
          description,
          importance,
          category: Number(category),
          tags: tags.split(',').map((tag) => tag.trim()).filter(Boolean),
        }),
      )
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 400) {
        const found = caught.fieldErrors()
        setErrors(found)
        if (Object.keys(found).length === 0) setProblem(messageOf(caught, 'Check the fields and try again.'))
      } else {
        setProblem(messageOf(caught, 'Your changes were not saved. Try again.'))
        if (caught instanceof ApiError && caught.status === 412) onStale()
      }
    } finally {
      setSaving(false)
    }
  }

  const invalid = (field: string) => (errors[field] ? { 'aria-invalid': true as const } : {})
  const error = (field: string) => errors[field] && <p className="field-error">{errors[field]}</p>

  return (
    <form className="panel panel-plain" onSubmit={save} aria-label="Edit request">
      <div className="panel-title">Edit request</div>
      {problem && (
        <p className="banner banner-error" role="alert">
          {problem}
        </p>
      )}
      <div className="field">
        <label>
          <span className="field-label">Title *</span>
          <input className="input" value={title} onChange={(event) => setTitle(event.target.value)} {...invalid('title')} />
        </label>
        {error('title')}
      </div>
      <div className="field">
        <label>
          <span className="field-label">Description *</span>
          <textarea className="input" rows={5} value={description} onChange={(event) => setDescription(event.target.value)} {...invalid('description')} />
        </label>
        {error('description')}
      </div>
      <div className="field-pair">
        <div className="field">
          <label>
            <span className="field-label">Category *</span>
            <select className="select" value={category} onChange={(event) => setCategory(event.target.value)} {...invalid('category')}>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
          {error('category')}
        </div>
        <div className="field">
          <label>
            <span className="field-label">Tags</span>
            <input className="input" value={tags} onChange={(event) => setTags(event.target.value)} {...invalid('tags')} />
          </label>
          {error('tags')}
        </div>
      </div>
      <div className="field">
        <label>
          <span className="field-label">Why is this important to you?</span>
          <textarea className="input" rows={3} value={importance} onChange={(event) => setImportance(event.target.value)} />
        </label>
      </div>
      <div className="actions">
        <button type="submit" className="btn btn-primary" disabled={saving}>
          Save changes
        </button>
        <button type="button" className="btn" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  )
}
