
import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { useReducedMotion } from 'motion/react'
import { ArrowDown } from 'lucide-react'
import type { CaseBundle } from '../types/contracts'
import { useText } from './language'
import { cash } from './format'

const Scene = lazy(() => import('./RetailScene'))

export default function Story({ item }: { item: CaseBundle }) {
  const t = useText()
  const s = item.strategy
  const r = s.recommendation

  const track = useRef<HTMLElement>(null)
  const progress = useRef(0)
  const [chapter, set] = useState(0)
  const reduced = useReducedMotion()

  const chapters = [
    'The imbalance',
    'The signal',
    'The source',
    'The decision',
    'The evidence',
  ]

  const titles = [
    'One store has too little. Another may have enough.',
    'See where demand is rising.',
    'Find stock that can help.',
    'Make every unit count.',
    'A clearer way to make stock decisions.',
  ]

  useEffect(() => {
    const node = track.current
    if (!node) return

    function update() {
      const height = node!.firstElementChild?.clientHeight || 1
      const p = Math.min(
        4,
        Math.max(0, -node!.getBoundingClientRect().top / height),
      )

      progress.current = p
      node!.style.setProperty('--progress', String((p + 1) / 5))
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

  const receiver = item.forecast.stores.find(
    (f) => f.store_id === s.receiving_store,
  )

  const observed = item.historical.observations.find(
    (o) => o.store_id === s.receiving_store,
  )

  const sourceStock = s.source_stock
  const reservedStock = s.assumptions.source_reserve
  const title = t(titles[chapter])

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
              ['historical', 'assumptions', 'scenarios', 'decision', 'review'].includes(
                n.id,
              ),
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
                ))}
                {' '}
              </span>
            ))}
          </h1>

          {/* CHAPTER 1 — THE BUSINESS PROBLEM */}
          {chapter === 0 && (
            <div className="imbalance">
              <p>
                {t(
                  'A shortage at one store may be an opportunity at another.',
                )}
              </p>

              <div className="line">
                <span>
                  {t('Receiving store')} #{s.receiving_store}
                </span>
                <strong className="status">
                  {t('Needs replenishment')}
                </strong>
              </div>

              <div className="line">
                <span>
                  {t('Source store')} #{s.source_store}
                </span>
                <strong className="status">
                  {t('Potential stock source')}
                </strong>
              </div>

              <small>{t('Illustrative business scenario')}</small>
            </div>
          )}

          {/* CHAPTER 2 — HISTORICAL DEMAND SIGNAL */}
          {chapter === 1 && (
            <div className="signal">
              {receiver && observed ? (
                <>
                  <p>
                    {t('Receiving store')} #{receiver.store_id}
                  </p>

                  <strong className="signalMetric">
                    {receiver.stockout_hours} {t('hours')}
                  </strong>

                  <p>{t('Observed stockout duration')}</p>

                  <div className="hours">
                    {observed.hourly_stockout.map((flag, i) => (
                      <span key={i} className={flag ? 'short' : ''}>
                        {item.historical.hours[i]}
                      </span>
                    ))}
                  </div>

                  <small>
                    {t(
                      'Historical observations show when the receiving store experienced stock shortages.',
                    )}
                  </small>

                  <p>
                    {t(
                      'Demand forecasts help estimate where additional stock may be needed.',
                    )}
                  </p>
                </>
              ) : (
                <p>{t('Historical observations unavailable')}</p>
              )}
            </div>
          )}

          {/* CHAPTER 3 — AVAILABLE SOURCE STOCK */}
          {chapter === 2 && (
            <div className="sourceStory">
              <p>{t('Source store inventory')}</p>

              <div className="line">
                <span>{t('Recorded stock')}</span>
                <b>{sourceStock}</b>
              </div>

              <div className="line">
                <span>{t('Reserved units')}</span>
                <b>{reservedStock}</b>
              </div>

              <div className="line">
                <span>{t('Maximum modeled transfer')}</span>
                <b>{s.maximum_feasible_transfer}</b>
              </div>

              <p>
                {t(
                  'NEXTMOVE accounts for existing reserves and modeled transfer limits before recommending a quantity.',
                )}
              </p>

              <small>
                {t('Modeled availability, subject to physical verification.')}
              </small>
            </div>
          )}

          {/* CHAPTER 4 — THE RECOMMENDATION */}
          {chapter === 3 && (
            <div className="decisionStory">
              <p>{t('Recommended action')}</p>

              <h2>
                #{s.source_store} → #{s.receiving_store}
              </h2>

              <div className="transferResult">
                <span>{t('Recommended transfer')}</span>
                <strong>{r.transfer_quantity}</strong>
                <small>{t('Standardized units')}</small>
              </div>

              <div className="contribution">
                <p>{t('Estimated additional contribution')}</p>
                <strong className="gain">
                  {cash(r.expected_gain_cny)}
                </strong>
              </div>

              <small>{t('Human review required')}</small>
            </div>
          )}

          {/* CHAPTER 5 — EVIDENCE AND LIMITATIONS */}
          {chapter === 4 && (
            <div className="evidenceStory">
              <p>{t('Evidence chain')}</p>

              <p>
                {t(
                  'Historical observations inform forecasts. Simulated scenarios and operational assumptions are then used to compare possible actions.',
                )}
              </p>

              <small>
                {t(
                  'Results are modeled estimates, not verified commercial outcomes. Store conditions require human verification.',
                )}
              </small>
            </div>
          )}
        </div>

        {/* EVIDENCE CHAIN */}
        {chapter === 4 && (
          <div className="chain">
            {[
              'Historical observations',
              'Demand forecasts',
              'Inventory constraints',
              'Scenario comparison',
              'Recommended action',
            ].map((k, i) => (
              <div key={k} style={{ animationDelay: i * 0.12 + 's' }}>
                <span>0{i + 1}</span>
                {t(k)}
              </div>
            ))}
          </div>
        )}

        {/* CHAPTER NAVIGATION */}
        <div className="rail">
          {chapters.map((c, i) => (
            <button
              key={c}
              aria-label={t(c)}
              aria-current={chapter === i ? 'step' : undefined}
              onClick={() => {
                const el = track.current
                if (!el) return

                window.scrollTo({
                  top:
                    window.scrollY +
                    el.getBoundingClientRect().top +
                    i * (el.firstElementChild?.clientHeight || 0),
                  behavior: 'smooth',
                })
              }}
            >
              0{i + 1}
            </button>
          ))}
        </div>

        {/* FOOTER */}
        <div className="storyFoot">
          <a className="cta" href="#overview">
            {t('Explore Live Demo')} <ArrowDown size={19} />
          </a>

          <span>
            {item.caseId} / {t('Simulated data')} ·{' '}
            {t('Illustrative stores')}
          </span>
        </div>
      </div>
    </section>
  )
}
