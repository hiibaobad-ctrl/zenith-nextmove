import { lazy, Suspense, useEffect, useState } from 'react'
import { ChevronsRight } from 'lucide-react'
import { loadCaseBundles } from '../lib/caseData'
import type { CaseBundle } from '../types/contracts'
import { Chinese, useText } from './language'
import Story from './Story'
import './style.css'
import Overview from './Overview'
const Lab = lazy(() => import('./Lab'))
const Legacy = lazy(async () => {
  await import('../index.css')
  return import('../App')
})
function Shell({ zh, toggle }: { zh: boolean; toggle: () => void }) {
  const t = useText(),
    [cases, setCases] = useState<CaseBundle[]>(),
    [failed, fail] = useState(false)
  function read() {
    loadCaseBundles()
      .then(setCases)
      .catch(() => fail(true))
  }
  useEffect(read, [])
  const first = cases?.find((c) => c.caseId === 'NM-001')
  if (location.search === '?original')
    return (
      <Suspense fallback={t('Reading case files…')}>
        <a href="./" className="return">
          ← NEXTMOVE
        </a>
        <Legacy />
      </Suspense>
    )
  return (
    <div className="move">
      <header>
        <button className="brand" onClick={() => window.scrollTo({ top: 0 })}>
          <ChevronsRight />
          NEXTMOVE <span>下一策</span>
        </button>
        <nav>
          <button aria-pressed={zh} onClick={toggle}>
            {zh ? 'EN / 中文' : 'English / 中文'}
          </button>
        </nav>
      </header>
      <Suspense fallback={<p>{t('Reading case files…')}</p>}>
        {first && cases ? (
          <main>
            <Story item={first} />
            <Overview item={first} />
            <Suspense fallback={<p>{t('Reading case files…')}</p>}>
              <Lab cases={cases} />
            </Suspense>
            <footer>
              <a href="?original">{t('Original workspace')} ↗</a>
            </footer>
          </main>
        ) : failed || cases ? (
          <p>
            {t('Case data unavailable')}{' '}
            <button
              onClick={() => {
                fail(false)
                read()
              }}
            >
              {t('Retry')}
            </button>
          </p>
        ) : (
          <p>{t('Reading case files…')}</p>
        )}
      </Suspense>
    </div>
  )
}
export default function Root() {
  const [zh, set] = useState(false)
  useEffect(() => {
    document.documentElement.lang = zh ? 'zh-CN' : 'en'
  }, [zh])
  return (
    <Chinese.Provider value={zh}>
      <Shell zh={zh} toggle={() => set(!zh)} />
    </Chinese.Provider>
  )
}
