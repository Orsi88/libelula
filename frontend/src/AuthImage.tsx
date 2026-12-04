import { useEffect, useState } from 'react'
import { request } from './api'

/** <img> cannot send the Authorization header, so the file is fetched and shown from a blob URL. */
export function AuthImage({ imageId, alt }: { imageId: string; alt: string }) {
  const [src, setSrc] = useState<string>()
  const [error, setError] = useState<string>()
  useEffect(() => {
    let url: string | undefined
    request(`/images/${imageId}/file`)
      .then((r) => r.blob())
      .then((b) => setSrc((url = URL.createObjectURL(b))))
      .catch((e: Error) => setError(e.message))
    return () => {
      if (url) URL.revokeObjectURL(url)
    }
  }, [imageId])
  if (error) return <span className="tag">{error}</span>
  return src ? <img src={src} alt={alt} /> : <span className="tag">Carregando imagem…</span>
}
