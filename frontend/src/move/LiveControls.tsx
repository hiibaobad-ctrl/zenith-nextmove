import { fields, type Inputs } from './live'
import { useText } from './language'
export function Delivery({
  minutes,
  change,
  step = 1,
}: {
  minutes: number
  change: (n: number) => void
  step?: number
}) {
  const t = useText()
  return (
    <label className="delivery">
      <span>
        {t('Delivery minutes')}
        <b>
          {minutes} {t('min').toLowerCase()}
        </b>
      </span>
      <input
        type="range"
        name="transfer_minutes"
        min={0}
        max={300}
        step={step}
        value={minutes}
        onChange={(e) => change(e.target.valueAsNumber)}
      />
      <span aria-hidden="true">
        0 <span>300</span>
      </span>
    </label>
  )
}
export function LiveControls({
  inputs,
  update,
  reset,
}: {
  inputs: Inputs
  update: (v: Inputs) => void
  reset: () => void
}) {
  const t = useText()
  return (
    <>
      <Delivery
        minutes={inputs.transfer_minutes}
        change={(v) => update({ ...inputs, transfer_minutes: v })}
      />
      <details className="custom">
        <summary>{t('Custom inputs')}</summary>
        <p>{t('stockHint')}</p>
        <div className="fields">
          {fields.map(([key, label, max, integer]) => (
            <label key={key}>
              {t(label)}
              <input
                type="number"
                name={key}
                min={0}
                max={max}
                required={key !== 'source_stock'}
                step={integer ? 1 : 'any'}
                placeholder={
                  key === 'source_stock' ? t('Automatic') : undefined
                }
                disabled={
                  key === 'source_stock_multiplier' &&
                  inputs.source_stock !== ''
                }
                value={inputs[key]}
                onChange={(e) => update({ ...inputs, [key]: e.target.value })}
              />
            </label>
          ))}
        </div>
        <label>
          <input
            type="checkbox"
            name="allow_markdown"
            checked={inputs.allow_markdown}
            onChange={(e) =>
              update({ ...inputs, allow_markdown: e.target.checked })
            }
          />{' '}
          {t('Allow markdown')}
        </label>
        <button type="button" onClick={reset}>
          {t('Reset inputs')}
        </button>
      </details>
    </>
  )
}
