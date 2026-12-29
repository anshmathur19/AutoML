import { useEffect, useRef, useState } from 'react'

const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

// A block that rises into view the first time it is scrolled to.
export function Reveal({ className = '', children, ...props }) {
  const element = useRef(null)
  const [seen, setSeen] = useState(false)

  useEffect(() => {
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        setSeen(true)
        observer.disconnect()
      }
    })
    observer.observe(element.current)
    return () => observer.disconnect()
  }, [])

  return (
    <section ref={element} className={`${className} reveal${seen ? ' in' : ''}`} {...props}>
      {children}
    </section>
  )
}

// A number that counts up. data-final lets a download taken mid-count show the real value.
export function CountUp({ value, format = (v) => Math.round(v).toString() }) {
  const [shown, setShown] = useState(value)

  useEffect(() => {
    if (reduced()) return
    let frame
    const start = performance.now()
    function tick(now) {
      const part = Math.min((now - start) / 800, 1)
      setShown(part < 1 ? value * (1 - (1 - part) ** 3) : value)
      if (part < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [value])

  return (
    <span className="stat" data-final={format(value)}>
      {format(shown)}
    </span>
  )
}
