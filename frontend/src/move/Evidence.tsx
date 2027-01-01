
import { motion, useReducedMotion } from 'motion/react'
import type { CaseBundle } from '../types/contracts'
import { useText } from './language'

export default function Evidence({
  item,
}: {
  live: boolean
  item: CaseBundle
  assumptions: import('../types/contracts').Assumptions
}) {
  const t = useText()
  const reduced = useReducedMotion()

  const steps = [
    {
      title: 'Understand store demand',
      description: 'See which stores need more stock.',
      number: '01',
    },
    {
      title: 'Find available stock',
      description: 'Identify stores that may have stock to share.',
      number: '02',
    },
    {
      title: 'Compare possible actions',
      description: 'Evaluate transfers and other business options.',
      number: '03',
    },
    {
      title: 'Recommend a decision',
      description: 'Choose an action based on expected business contribution.',
      number: '04',
    },
  ]

  return (
    <section id="evidence" className="band evidence">
      <small>{item.caseId}</small>

      <h2>{t('How NEXTMOVE works')}</h2>

      <p>
        {t(
          'From store demand to a practical recommendation, NEXTMOVE connects the information needed to make better stock decisions.',
        )}
      </p>

      <div className="flow">
        {steps.map((step, i) => (
          <motion.div
            key={step.number}
            initial={reduced ? false : { opacity: 0, y: 10 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ delay: reduced ? 0 : i * 0.09 }}
          >
            <small>{step.number}</small>
            <h3>{t(step.title)}</h3>
            <p>{t(step.description)}</p>
          </motion.div>
        ))}
      </div>
    </section>
  )
}
