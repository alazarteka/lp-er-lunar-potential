\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{agujournal2025}[2026/04/08 Local AGU manuscript compatibility wrapper]

\DeclareOption{linenumbers}{}
\DeclareOption*{\PassOptionsToClass{\CurrentOption}{article}}
\ProcessOptions\relax

\LoadClass[11pt]{article}

\RequirePackage[margin=1in]{geometry}
\RequirePackage{amsmath,amssymb}
\RequirePackage{siunitx}
\RequirePackage{booktabs,tabularx,longtable,array}
\RequirePackage{graphicx}
\RequirePackage{xcolor}
\RequirePackage{microtype}
\RequirePackage{hyperref}
\RequirePackage{enumitem}
\RequirePackage{titlesec}
\RequirePackage{setspace}
\RequirePackage[switch]{lineno}
\RequirePackage[section]{placeins}
\RequirePackage{apacite}

\hypersetup{
  colorlinks=true,
  linkcolor=blue!50!black,
  urlcolor=blue!60!black,
  citecolor=blue!50!black
}

\graphicspath{{figures/}{figures/recovered/}}
\setlist[itemize]{leftmargin=1.4em}
\setlist[enumerate]{leftmargin=1.6em}
\setlength{\emergencystretch}{2em}
\renewcommand\linenumberfont{\normalfont\tiny\color{gray}}
\AtBeginDocument{\doublespacing\linenumbers}

\makeatletter

\newcommand{\@journalname}{}
\newcommand{\@authors}{}
\newcommand{\@affiliations}{}
\newcommand{\@authoraddr}{}
\newcommand{\@authorrunninghead}{}
\newcommand{\@titlerunninghead}{}
\newcommand{\@keypointi}{}
\newcommand{\@keypointii}{}
\newcommand{\@keypointiii}{}
\newcommand{\@keywords}{}

\newcommand{\journalname}[1]{\gdef\@journalname{#1}}
\newcommand{\authors}[1]{\gdef\@authors{#1}}
\newcommand{\affil}[1]{\textsuperscript{#1}}
\newcommand{\affiliation}[2]{\g@addto@macro\@affiliations{\noindent\textsuperscript{#1}#2\par}}
\newcommand{\authoraddr}[1]{\gdef\@authoraddr{#1}}
\newcommand{\correspondingauthor}[2]{\gdef\@authoraddr{\textbf{Corresponding author:} #1\\\textbf{Email:} #2}}
\newcommand{\authorrunninghead}[1]{\gdef\@authorrunninghead{#1}}
\newcommand{\titlerunninghead}[1]{\gdef\@titlerunninghead{#1}}
\newcommand{\keypoints}[3]{%
  \gdef\@keypointi{#1}%
  \gdef\@keypointii{#2}%
  \gdef\@keypointiii{#3}%
}
\newcommand{\keywords}[1]{\gdef\@keywords{#1}}
\newcommand{\printkeywords}{%
  \par\medskip
  \noindent\textbf{Keywords: }\@keywords\par
}

\newenvironment{plainlanguagesummary}
  {\par\medskip\noindent\textbf{Plain Language Summary}\par\noindent}
  {\par}

\renewcommand{\maketitle}{%
  \thispagestyle{plain}%
  \begingroup
  \centering
  {\small\scshape \@journalname\par}
  \vspace{1.25em}
  {\LARGE\bfseries \@title\par}
  \vspace{1em}
  {\large \@authors\par}
  \vspace{0.75em}
  {\normalsize
    \begin{minipage}{0.9\textwidth}
      \centering
      \@affiliations
    \end{minipage}\par
  }
  \vspace{1em}
  {\small
    \begin{minipage}{0.9\textwidth}
      \noindent\@authoraddr
    \end{minipage}\par
  }
  \endgroup
  \vspace{1.5em}
  \noindent\textbf{Key Points}
  \begin{itemize}
    \item \@keypointi
    \item \@keypointii
    \item \@keypointiii
  \end{itemize}
  \vspace{1em}
}

\makeatother
