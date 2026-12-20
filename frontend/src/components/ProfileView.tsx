import type { Bullet, Experience, Link, Profile } from '../api/types.ts'
import { safeHref } from '../lib/links.ts'

function dateRange(start: string, end: string): string {
  if (start && end) return `${start} – ${end}`
  return start || end
}

function LinkItem({ link }: { link: Link }) {
  const text = link.label || link.url
  const href = safeHref(link.url)
  if (!href) return <span>{text}</span>
  return (
    <a href={href} target="_blank" rel="noreferrer noopener">
      {text}
    </a>
  )
}

function BulletList({ bullets }: { bullets: Bullet[] }) {
  if (bullets.length === 0) return null
  return (
    <ul className="resume-bullets">
      {bullets.map((bullet) => (
        <li key={bullet.id}>{bullet.text}</li>
      ))}
    </ul>
  )
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="resume-section" aria-label={title}>
      <h2 className="resume-section-title">{title}</h2>
      {children}
    </section>
  )
}

function ExperienceSection({ title, items }: { title: string; items: Experience[] }) {
  if (items.length === 0) return null
  return (
    <Section title={title}>
      {items.map((item) => (
        <div className="resume-entry" key={item.id}>
          <div className="resume-entry-head">
            <span className="resume-entry-title">
              {item.role}, {item.company}
            </span>
            <span className="resume-meta">{dateRange(item.start, item.end)}</span>
          </div>
          {item.location && <div className="resume-meta">{item.location}</div>}
          <BulletList bullets={item.bullets} />
        </div>
      ))}
    </Section>
  )
}

/** A read-only view of a profile, laid out roughly like the resume it came from. */
export default function ProfileView({ profile }: { profile: Profile }) {
  const { contact } = profile
  const contactLines = [contact.email, contact.phone, contact.location].filter(Boolean)

  return (
    <div className="resume">
      <header>
        <p className="resume-name">{contact.name || 'No name found'}</p>
        {(contactLines.length > 0 || contact.links.length > 0) && (
          <ul className="resume-contact">
            {contactLines.map((line) => (
              <li key={line}>{line}</li>
            ))}
            {contact.links.map((link) => (
              <li key={`${link.label}-${link.url}`}>
                <LinkItem link={link} />
              </li>
            ))}
          </ul>
        )}
      </header>

      {profile.education.length > 0 && (
        <Section title="Education">
          {profile.education.map((item) => (
            <div className="resume-entry" key={item.id}>
              <div className="resume-entry-head">
                <span className="resume-entry-title">{item.institution}</span>
                <span className="resume-meta">{dateRange(item.start, item.end)}</span>
              </div>
              <div className="resume-meta">{[item.degree, item.grade].filter(Boolean).join(', ')}</div>
            </div>
          ))}
        </Section>
      )}

      <ExperienceSection title="Experience" items={profile.experience} />
      <ExperienceSection title="Additional experience" items={profile.additional_experience} />
      <ExperienceSection title="Leadership" items={profile.leadership} />

      {profile.projects.length > 0 && (
        <Section title="Projects">
          {profile.projects.map((item) => (
            <div className="resume-entry" key={item.id}>
              <div className="resume-entry-head">
                <span className="resume-entry-title">{item.name}</span>
                {item.tech.length > 0 && <span className="resume-meta">{item.tech.join(', ')}</span>}
              </div>
              {item.links.length > 0 && (
                <ul className="resume-contact">
                  {item.links.map((link) => (
                    <li key={`${link.label}-${link.url}`}>
                      <LinkItem link={link} />
                    </li>
                  ))}
                </ul>
              )}
              <BulletList bullets={item.bullets} />
            </div>
          ))}
        </Section>
      )}

      {profile.skill_groups.length > 0 && (
        <Section title="Skills">
          <dl className="resume-skills">
            {profile.skill_groups.map((group) => (
              <div className="resume-skill-row" key={group.id}>
                <dt>{group.category}</dt>
                <dd>{group.skills.map((skill) => skill.name).join(', ')}</dd>
              </div>
            ))}
          </dl>
        </Section>
      )}

      {profile.achievements.length > 0 && (
        <Section title="Achievements">
          <ul className="resume-bullets">
            {profile.achievements.map((item) => (
              <li key={item.id}>{item.text}</li>
            ))}
          </ul>
        </Section>
      )}

      {profile.certifications.length > 0 && (
        <Section title="Certifications">
          {profile.certifications.map((item) => (
            <div className="resume-entry" key={item.id}>
              <div className="resume-entry-head">
                <span className="resume-entry-title">{item.name}</span>
                <span className="resume-meta">{item.date}</span>
              </div>
              <div className="resume-meta">
                {item.issuer}
                {item.link && (
                  <>
                    {item.issuer && ' '}
                    <LinkItem link={{ label: 'View certificate', url: item.link }} />
                  </>
                )}
              </div>
            </div>
          ))}
        </Section>
      )}
    </div>
  )
}