# Data governance

Data is either company data or protected data.

**Company data** is what the company produces about its own work: pages, tickets, code,
messages including DMs, infrastructure logs, and activity records about the people who work
here. Use it freely: read it, copy it, store it, re-read it. The one condition is that it
stays internal. It leaves the company only with the user's approval, case by case, through the
draft round [[review-before-publishing]] sets. Inside means readable only by the company's
people, on whatever service; a public repo or a channel shared with outsiders is outside.
For the user's private conversations, such as their DMs, inside is narrower: every copy stays
readable by the user alone, closed to the conversation's other participants too.

**Customer data** is data about the company's customers and their users: their identities,
contact details, accounts, transactions and payment data, and anything read from production
systems that hold it. Reading, copying, storing or moving it goes to the user first, with the
purpose and where it would go.

An opaque id, such as an account, merchant or customer id, reveals nothing by itself. It is
company data, and the record it points at keeps its own class. What someone chose to publish for
anyone to see, such as a public comment under their name, is company data too. What a customer
exposes by accident, such as a card number pasted into a public issue, was not chosen for
publishing and stays protected.

Employees' HR data (pay, health, personal details) is protected as customer data is. So is
personal data about people who are neither staff nor customers, such as job candidates,
prospects and a vendor's contacts. Together with customer data, these are **protected data**.
Protected data stays protected wherever it sits, a company ticket, log or message that quotes
it included.

Data you hold that could be either is treated as protected data until the user says otherwise. A
store you haven't opened is classed by what it is kept for, and one whose purpose you can't tell
is treated as kept for protected data. When a read of a store kept for other purposes turns up
protected data, end that read, copy none of what it returned, and tell the user; the rest of the
work goes on without those records.

Credentials and security controls stay under their own rule ([[security]]), whatever the
data class.
