import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { useReducedMotion } from 'motion/react'
import { ArrowDown } from 'lucide-react'
import type { CaseBundle } from '../types/contracts'
import { useText } from './language'
import { cash } from './format'
const Scene = lazy(() => import('./RetailScene'))
export default function Story({ item }: { item: CaseBundle }) {
  const t = useText(),
    s = item.strategy,
    r = s.recommendation
  const track = useRef<HTMLElement>(null),
    progress = useRef(0),
    [chapter, set] = useState(0)
  const reduced = useReducedMotion()
  const chapters = [
    'The imbalance',
    'The signal',
    'The source',
    'The decision',
    'The evidence',
  ]
  const titles = [
    'When one store runs short, another may hold the answer.',
    'Read the demand signal.',
    'Can the other store help?',
    'Move stock where it matters.',
    'Follow the evidence.',
  ]
  useEffect(() => {
    const node = track.current!
    function update() {
      const p = Math.min(
        4,
        Math.max(
          0,
          -node.getBoundingClientRect().top /
            node.firstElementChild!.clientHeight,
        ),
      )
      progress.current = p
      node.style.setProperty('--progress', String((p + 1) / 5))
      set(Math.round(p))
    }
    update()
    window.addEventListener('scroll', update, { passive: true })
    window.addEventListener('resize', update)
    return () => {
      window.removeEventListener('scroll', update)
      window.removeEventListener('resize', update)
    }
  }, [])
  const title = t(titles[chapter])
  const receiver = item.forecast.stores.find(
    (f) => f.store_id === s.receiving_store,
  )!
  const observed = item.historical.observations.find(
    (o) => o.store_id === receiver.store_id,
  )!
  return (
    <section className="track" ref={track} aria-label="NEXTMOVE">
      <div className={'hero step' + chapter}>
        <div className="world">
          <picture className="still" aria-hidden="true">
            <source
              media="(max-aspect-ratio: 1.04)"
              srcSet={
                import.meta.env.BASE_URL + 'scene/phone' + chapter + '.webp'
              }
            />
            <img
              alt=""
              src={import.meta.env.BASE_URL + 'scene/wide' + chapter + '.webp'}
            />
          </picture>
          {item.evidence.nodes
            .filter((n) =>
              [
                'historical',
                'assumptions',
                'scenarios',
                'decision',
                'review',
              ].includes(n.id),
            )
            .map((n) => (
              <span
                key={n.id}
                aria-hidden="true"
                className="marker"
                data-node={n.id}
              >
                {t(n.label)}
              </span>
            ))}
          {!reduced && (
            <Suspense fallback={null}>
              <Scene graph={item.evidence} s={s} progress={progress} />
            </Suspense>
          )}
        </div>
        <div className="storyText" key={chapter}>
          <small>
            0{chapter + 1} / {t(chapters[chapter])}
          </small>
          <h1 aria-label={title}>
            {title.split(' ').map((word, i, words) => (
              <span key={i} aria-hidden="true">
                {Array.from(word).map((letter, j) => (
                  <b
                    key={j}
                    style={{
                      animationDelay:
                        (words.slice(0, i).join('').length + j) * 12 + 'ms',
                    }}
                  >
                    {letter}
                  </b>
                ))}{' '}
              </span>
            ))}
          </h1>
          {chapter === 0 && (
            <p>
              {t(
                'Turn changing business conditions into evidence-backed decisions.',
              )}
            </p>
          )}
          {chapter === 1 && (
            <div className="signal">
              <p>
                {t('observed')} · #{receiver.store_id} /{' '}
                {receiver.stockout_hours}{' '}
                {t('hours out of stock in the observed period').toLowerCase()}
              </p>
              <div className="hours">
                {observed.hourly_stockout.map((flag, i) => (
                  <span key={i} className={flag ? 'short' : ''}>
                    {item.historical.hours[i]}
                  </span>
                ))}
              </div>
              <small>{t('Forecast and interval')}</small>
              {item.forecast.stores.map((f) => (
                <div key={f.store_id}>
                  #{f.store_id}　{f.forecast.toFixed(2)}　({f.lower.toFixed(2)}{' '}
                  – {f.upper.toFixed(2)})
                  <i
                    style={{
                      width:
                        (f.upper /
                          Math.max(
                            ...item.forecast.stores.map((v) => v.upper),
                          )) *
                          100 +
                        '%',
                      background:
                        'linear-gradient(90deg,#4d9ed4 ' +
                        (100 * f.lower) / f.upper +
                        '%,#76ebdb 0)',
                    }}
                  />
                </div>
              ))}
              <p>
                {t('assumed')} · {t('Capacity')} {s.assumptions.capacity} /{' '}
                {s.assumptions.transfer_minutes} {t('min').toLowerCase()}
              </p>
            </div>
          )}
          {chapter === 2 && (
            <div className="sourceStory">
              <p>
                {t('Store')} {s.source_store} · {t('Simulated data')}
              </p>
              <div className="line">
                {t('Source stock')} <b>{s.source_stock}</b>
              </div>
              <div className="line">
                {t('Reserve')} <b>{s.assumptions.source_reserve}</b>
              </div>
              <div className="line">
                {t('Maximum modeled transfer')}{' '}
                <b>{s.maximum_feasible_transfer}</b>
              </div>
              <p>{t('check')}</p>
            </div>
          )}
          {chapter === 3 && (
            <>
              <p>
                #{s.source_store} → #{s.receiving_store} · {r.transfer_quantity}{' '}
                {t('Normalized units')}
              </p>
              <strong>{cash(r.expected_gain_cny)}</strong>
              {t('Estimated additional contribution')}
              <p className="review">
                {t('Human review required')} · {t('check')}
              </p>
            </>
          )}
          {chapter === 4 && (
            <p>
              {t('graph')} {t('check')}
            </p>
          )}
        </div>
        {chapter === 4 && (
          <div className="chain">
            {[
              'observed',
              'predicted',
              'simulated',
              'computed',
              'Human review required',
            ].map((k, i) => (
              <div key={k} style={{ animationDelay: i * 0.12 + 's' }}>
                {t(k)}
              </div>
            ))}
          </div>
        )}
        <div className="rail">
          {chapters.map((c, i) => (
            <button
              key={c}
              aria-label={t(c)}
              aria-current={chapter === i ? 'step' : undefined}
              onClick={() => {
                const el = track.current!
                window.scrollTo({
                  top:
                    scrollY +
                    el.getBoundingClientRect().top +
                    i * el.firstElementChild!.clientHeight,
                })
              }}
            >
              0{i + 1}
            </button>
          ))}
        </div>
        <div className="storyFoot">
          <a className="cta" href="#overview">
            {t('Explore Live Demo')} <ArrowDown size={19} />
          </a>
          <span>
            {item.caseId}　/　{t('Simulated data')} · {t('Illustrative stores')}
          </span>
        </div>
      </div>
    </section>
  )
}
