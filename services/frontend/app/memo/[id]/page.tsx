import { MemoView } from '@/memo_engine/MemoView'

export default function MemoPage({ params }: { params: { id: string } }) {
  return <MemoView id={params.id} />
}
