export default function PresentationLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="h-screen overflow-hidden bg-black">
      {children}
    </div>
  )
}
