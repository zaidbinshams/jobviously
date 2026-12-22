"""An invented resume, as the user's own LaTeX file and as the template a good conversion would make from it.

SOURCE is written the way popular one-page resume files are: custom commands such as \\resumeSubheading, comments, and the
two pdfTeX-only lines at the top. TEMPLATE is what Gemini is asked to produce from it: the same document with the
resume's own words replaced by placeholders. Both describe the same person, PROFILE.
"""

import re

from app.schemas.layout import ProposedTemplate
from app.schemas.profile import Profile

PROFILE = {
    "contact": {
        "name": "Jane Q. Doe",
        "email": "jane@example.com",
        "phone": "+1 555 010 0101",
        "location": "Pune, India",
        "links": [
            {"label": "GitHub", "url": "https://github.com/janedoe"},
            {"label": "LinkedIn", "url": "https://linkedin.com/in/janedoe"},
        ],
    },
    "education": [
        {"id": "e1", "institution": "Example University", "degree": "B.Tech. in Computer Science", "start": "2023", "end": "June 2027", "grade": "CGPA: 8.5"}
    ],
    "experience": [
        {
            "id": "x1",
            "company": "Acme & Sons",
            "role": "Software Intern",
            "location": "Remote",
            "start": "May 2025",
            "end": "July 2025",
            "bullets": [
                {"id": "b1", "text": "Built a billing dashboard used by the finance team every week."},
                {"id": "b2", "text": "Cut report generation time by half with a smarter query."},
            ],
        }
    ],
    "additional_experience": [
        {
            "id": "a1",
            "company": "Daily Blog",
            "role": "Content Writer",
            "location": "",
            "start": "Sep 2022",
            "end": "Present",
            "bullets": [{"id": "b3", "text": "Wrote weekly articles on consumer technology."}],
        }
    ],
    "leadership": [
        {
            "id": "l1",
            "company": "Coding Club",
            "role": "Treasurer",
            "location": "",
            "start": "2024",
            "end": "2025",
            "bullets": [{"id": "b4", "text": "Managed a yearly budget for the club's events."}],
        }
    ],
    "projects": [
        {
            "id": "p1",
            "name": "Todo Tracker",
            "tech": ["TypeScript", "React"],
            "links": [{"label": "GitHub", "url": "https://github.com/janedoe/todo"}],
            "bullets": [{"id": "b5", "text": "Built a task tracker with offline support and reminders."}],
        }
    ],
    "skill_groups": [
        {"id": "g1", "category": "Languages", "skills": [{"id": "s1", "name": "Python"}, {"id": "s2", "name": "C++"}]},
        {"id": "g2", "category": "Frameworks", "skills": [{"id": "s3", "name": "FastAPI"}, {"id": "s4", "name": "React"}]},
    ],
    "achievements": [{"id": "ac1", "text": "Won first place at the college hackathon."}],
    "certifications": [
        {"id": "c1", "name": "Cloud Practitioner", "issuer": "Example Academy", "date": "2025", "link": "https://example.com/cert"}
    ],
}


def profile() -> Profile:
    return Profile.model_validate(PROFILE)


PREAMBLE = r"""\documentclass[letterpaper,11pt]{article}

\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{lmodern}
\usepackage[top=0.5in,bottom=0.5in,left=0.6in,right=0.6in]{geometry}
\usepackage{titlesec}
\usepackage[usenames,dvipsnames]{xcolor}
\usepackage{enumitem}
\usepackage[hidelinks]{hyperref}
\usepackage{fancyhdr}
%PDFTEX%
\pagestyle{fancy}
\fancyhf{}
\fancyfoot{}
\renewcommand{\headrulewidth}{0pt}
\renewcommand{\footrulewidth}{0pt}

\raggedbottom
\raggedright
\setlength{\tabcolsep}{0in}

\titleformat{\section}{\vspace{-4pt}\scshape\raggedright\large}{}{0em}{}[\color{black}\titlerule \vspace{-5pt}]

\newcommand{\resumeItem}[1]{\item\small{#1 \vspace{-2pt}}}
\newcommand{\resumeSubheading}[4]{%
  \vspace{-2pt}\item
    \begin{tabular*}{0.97\textwidth}[t]{l@{\extracolsep{\fill}}r}
      \textbf{#1} & #2 \\
      \textit{\small#3} & \textit{\small #4} \\
    \end{tabular*}\vspace{-7pt}}
\newcommand{\resumeProjectHeading}[2]{%
    \item
    \begin{tabular*}{0.97\textwidth}{l@{\extracolsep{\fill}}r}
      \small#1 & #2 \\
    \end{tabular*}\vspace{-7pt}}
\newcommand{\resumeSubHeadingListStart}{\begin{itemize}[leftmargin=0.15in, label={}]}
\newcommand{\resumeSubHeadingListEnd}{\end{itemize}}
\newcommand{\resumeItemListStart}{\begin{itemize}}
\newcommand{\resumeItemListEnd}{\end{itemize}\vspace{-5pt}}
"""

# The user's own file. It has comments, and the two lines that only pdfTeX understands.
SOURCE = (
    "%-------------------------\n% My resume\n%-------------------------\n\n"
    + PREAMBLE.replace("%PDFTEX%", "\\input{glyphtounicode}\n\\pdfgentounicode=1 %Try to generate ATS friendly pdf\n")
    + r"""
\begin{document}

%----------HEADING----------
\begin{center}
    {\Huge \scshape Jane Q. Doe} \\ \vspace{1pt}
    \small \href{mailto:jane@example.com}{\underline{jane@example.com}} $|$ +1 555 010 0101 $|$ Pune, India $|$ \href{https://github.com/janedoe}{\underline{GitHub}} $|$ \href{https://linkedin.com/in/janedoe}{\underline{LinkedIn}}
\end{center}

%-----------EDUCATION-----------
\section{Education}
  \resumeSubHeadingListStart
    \resumeSubheading
      {Example University}{2023 -- June 2027}
      {B.Tech. in Computer Science}{CGPA: 8.5}
  \resumeSubHeadingListEnd

%-----------EXPERIENCE-----------
\section{Experience}
  \resumeSubHeadingListStart
    \resumeSubheading
      {Software Intern}{May 2025 -- July 2025}
      {Acme \& Sons}{Remote}
      \resumeItemListStart
        \resumeItem{Built a billing dashboard used by the finance team every week.}
        \resumeItem{Cut report generation time by half with a smarter query.}
      \resumeItemListEnd
  \resumeSubHeadingListEnd

%-----------PROJECTS-----------
\section{Projects}
    \resumeSubHeadingListStart
      \resumeProjectHeading
          {\textbf{Todo Tracker} $|$ \emph{TypeScript, React}}{\href{https://github.com/janedoe/todo}{GitHub}}
          \resumeItemListStart
            \resumeItem{Built a task tracker with offline support and reminders.}
          \resumeItemListEnd
    \resumeSubHeadingListEnd

%-----------LEADERSHIP-----------
\section{Leadership}
  \resumeSubHeadingListStart
    \resumeSubheading
      {Treasurer}{2024 -- 2025}
      {Coding Club}{}
      \resumeItemListStart
        \resumeItem{Managed a yearly budget for the club's events.}
      \resumeItemListEnd
  \resumeSubHeadingListEnd

%-----------TECHNICAL SKILLS-----------
\section{Technical Skills}
 \begin{itemize}[leftmargin=0.15in, label={}]
    \small{\item{
     \textbf{Languages}{: Python, C++} \\
     \textbf{Frameworks}{: FastAPI, React}
    }}
 \end{itemize}

%-----------ACHIEVEMENTS-----------
\section{Achievements}
 \begin{itemize}[leftmargin=0.15in]
   \resumeItem{Won first place at the college hackathon.}
 \end{itemize}

%-----------CERTIFICATIONS-----------
\section{Certifications}
 \begin{itemize}[leftmargin=0.15in]
   \resumeItem{Cloud Practitioner --- Example Academy, 2025 (\href{https://example.com/cert}{link})}
 \end{itemize}

%-----------ADDITIONAL EXPERIENCE-----------
\section{Additional Experience}
  \resumeSubHeadingListStart
    \resumeSubheading
      {Content Writer}{Sep 2022 -- Present}
      {Daily Blog}{}
      \resumeItemListStart
        \resumeItem{Wrote weekly articles on consumer technology.}
      \resumeItemListEnd
  \resumeSubHeadingListEnd

\end{document}
"""
)


def _roles(key: str, heading: str) -> str:
    return rf"""<% if {key} %>
\section{{{heading}}}
  \resumeSubHeadingListStart
<% for e in {key} %>
    \resumeSubheading
      {{<< e.role >>}}{{<< e.dates >>}}
      {{<< e.company >>}}{{<< e.location >>}}
<% if e.bullets %>
      \resumeItemListStart
<% for b in e.bullets %>
        \resumeItem{{<< b >>}}
<% endfor %>
      \resumeItemListEnd
<% endif %>
<% endfor %>
  \resumeSubHeadingListEnd
<% endif %>
<# end {key} #>
"""


# What a good conversion of SOURCE looks like. Sections are closed with an "end" marker comment so a test can remove one.
TEMPLATE = (
    PREAMBLE.replace("%PDFTEX%", "")
    + r"""
\begin{document}

\begin{center}
    {\Huge \scshape << name >>} \\ \vspace{1pt}
<% if contact %>
    \small <% for item in contact %><% if item.url %>\href{<< item.url >>}{\underline{<< item.text >>}}<% else %><< item.text >><% endif %><% if not loop.last %> $|$ <% endif %><% endfor %>

<% endif %>
\end{center}

<% if education %>
\section{Education}
  \resumeSubHeadingListStart
<% for e in education %>
    \resumeSubheading
      {<< e.institution >>}{<< e.dates >>}
      {<< e.degree >>}{<< e.grade >>}
<% endfor %>
  \resumeSubHeadingListEnd
<% endif %>
<# end education #>
"""
    + _roles("experience", "Experience")
    + r"""
<% if projects %>
\section{Projects}
    \resumeSubHeadingListStart
<% for p in projects %>
      \resumeProjectHeading
          {\textbf{<< p.name >>}<% if p.tech %> $|$ \emph{<< p.tech >>}<% endif %>}{<% for l in p.links %><% if l.url %>\href{<< l.url >>}{<< l.label >>}<% else %><< l.label >><% endif %><% if not loop.last %>, <% endif %><% endfor %>}
<% if p.bullets %>
          \resumeItemListStart
<% for b in p.bullets %>
            \resumeItem{<< b >>}
<% endfor %>
          \resumeItemListEnd
<% endif %>
<% endfor %>
    \resumeSubHeadingListEnd
<% endif %>
<# end projects #>
"""
    + _roles("leadership", "Leadership")
    + r"""
<% if skills %>
\section{Technical Skills}
 \begin{itemize}[leftmargin=0.15in, label={}]
    \small{\item{
<% for s in skills %>
     \textbf{<< s.category >>}{: << s.names >>}<% if not loop.last %> \\<% endif %>

<% endfor %>
    }}
 \end{itemize}
<% endif %>
<# end skills #>

<% if achievements %>
\section{Achievements}
 \begin{itemize}[leftmargin=0.15in]
<% for a in achievements %>
   \resumeItem{<< a >>}
<% endfor %>
 \end{itemize}
<% endif %>
<# end achievements #>

<% if certifications %>
\section{Certifications}
 \begin{itemize}[leftmargin=0.15in]
<% for c in certifications %>
   \resumeItem{<< c.name >><% if c.details %> --- << c.details >><% endif %><% if c.url %> (\href{<< c.url >>}{link})<% endif %>}
<% endfor %>
 \end{itemize}
<% endif %>
<# end certifications #>

"""
    + _roles("additional_experience", "Additional Experience")
    + r"""
\end{document}
"""
)


def without_section(template: str, key: str) -> str:
    """The template with one section taken out, as if the user's layout had no place for it."""
    pattern = rf"<% if {key} %>.*?<# end {key} #>\n?"
    result, count = re.subn(pattern, "", template, flags=re.DOTALL)
    assert count == 1, key
    return result


# A conversion that left a sentence of the old resume in the template.
LEFTOVER = TEMPLATE.replace("\\resumeItem{<< a >>}", "\\resumeItem{Won first place at the college hackathon.}")


class FakeGemini:
    """Replies with the given templates in turn and remembers what it was asked."""

    def __init__(self, *templates: str):
        self.templates = list(templates)
        self.prompts: list[str] = []
        self.instructions: list[str] = []

    def __call__(self, prompt, schema, *, system_instruction=None, temperature=0.2, client=None):
        assert schema is ProposedTemplate
        self.prompts.append(prompt)
        self.instructions.append(system_instruction or "")
        return ProposedTemplate(template=self.templates.pop(0))