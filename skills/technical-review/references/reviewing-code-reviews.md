# Code Review Best Practices (Jeremy Kibbey, Medium, "reviewing-code-reviews")

Source: https://kibbeyj.medium.com/reviewing-code-reviews-39bd32d861ec
Fetched: 2026-10-20
Cited by the Technical Standards page under: How to code review ("aside from the excellent advice in this article")
Form: full text, taken from the author's Medium RSS feed because the article page refuses scripted requests

---

# Code Review Best Practices

Code reviews are critical for creating quality software and helping engineers grow, but they are often done poorly and inconsistently.

Adding structure to your team’s code reviews can reduce bugs, increase code quality and help your engineers level up. Below are some best practices you can do to make sure you are getting the most from your code reviews.

## Set Aside Enough Time
Code reviews are important and deserve your full attention.

Set aside a reasonable block of time to complete your reviews. During this time be 100% focused on the review and don’t multi task.

If you don’t have time to complete a code review in one sitting, delay until you have time to review it uninterrupted.

## Give Actionable Feedback
When giving feedback, be clear on the issue. Examples of good critique would be “breaks encapsulation” or “mutates a parameter”. Resist generic comments like “this is bad”.

If you can not clearly articulate why you think something is improper, ask a colleague for help explaining the issue. If neither of you can come up with a clear explanation, it may mean the critique is not important enough to include in the review.

## Understand the Problem Being Solved
In the middle of a code review, have you ever realized you have no idea why the PR (pull request) was created?

If you get a PR and it doesn’t give context on the purpose of the change, stop and get the author to detail the objectives of the PR.

Once you understand the problem being solved, take time to evaluate if the solution adequately addresses the problem. Think through corner cases and determine the implications the changes could have for other parts of the system, to the overall product and to the customer experience.

It is your job to help verify the author has adequately thought through the potential first and second order implications of the changes being made.

## Check for Maintainability
Good code is maintainable code. Maintainability can be summed up in two simple questions:

- How quickly can you meaningfully alter the functionality of the code?
- What is the likelihood any changes you make will result in unintended consequences?
Code maintainability is a massive rabbit hole, but some things to look for to determine if code is maintainable are:

- Separation of Concerns
- Testability (can you easily write meaningful tests against the code)
- Reasonable, Cohesive Abstractions
- Appropriate Immutability

## Optimize for Clarity
If you were handed the code changes with no other context, could you reasonably reverse engineer the purpose of this PR? If the answer is ‘no’, then offer suggestions to make the code easier to understand.

Likely the next person who reads this code will have very little context on why it was written the way it was and any thing you can do to make their life easier is time well spent.

Things that can help with clarity include good naming, a declarative coding style, consistency with existing conventions in the code and applying relevant patterns for the problem being solved.

## Have Documented Team Coding Standards
Take the time to make sure your team has alignment on team coding standards and they are documented. Doing this will help keep code reviews focused on improving the code and not on engineering style differences.

## Be Thoughtful about Suggesting Improvements
We all want to become better engineers. If you see something that could be done in a more elegant manner, then offer a suggestion.

This is a chance to share some knowledge or practical experience you have picked up along the way, not impose your style on others.

If you can’t offer the suggestion in a way that is perceived by the author of the code as being well intended and helpful, it is probably better to skip suggestions that are not important to code quality.

## Create Better Code and Better Engineers
If your team doesn’t already have a documented code review process, create one today to help accelerate your teams growth.
