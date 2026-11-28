# School WhatsApp FAQ Assistant

## 1. Overview

Build a separate WhatsApp assistant service for schools.

-   Each school has its own WhatsApp Business number and its own AI
    assistant.
-   Parents can ask questions through the school's WhatsApp number at
    any time.
-   The assistant answers only using FAQs and information approved by
    that school.
-   If the assistant cannot find an approved answer, or the message is
    urgent, it passes the conversation to school staff.
-   Staff reply to parents through the same WhatsApp chat.

KidzCorner remains the main platform where each school manages its
settings, FAQs, staff, and conversations. The WhatsApp assistant is a
separate service that connects securely to KidzCorner and handles
messaging.

## 2. How a Parent's Message Is Handled

1.  A parent sends a text message or voice note to the school's WhatsApp
    number.
2.  The assistant identifies the school from the WhatsApp number.
3.  The assistant checks that school's approved FAQs.
4.  If an approved answer is available, the assistant replies to the
    parent.
5.  If no approved answer is available, the assistant passes the
    question to school staff through KidzCorner.
6.  If the message is urgent, it is sent to staff immediately and is not
    answered by AI.
7.  A staff member replies in KidzCorner, and the assistant delivers the
    reply to the parent through WhatsApp.

The assistant must not invent answers. It must use only information
approved by the school.

## 3. Responsibilities of Each Application

### KidzCorner (existing application)

KidzCorner is the single place where schools manage:

-   The school's WhatsApp number.
-   FAQs and their answers.
-   School settings, including office hours, holidays, greeting, tone,
    languages, and staff contacts.
-   Parent conversations and the WhatsApp inbox.
-   Unanswered questions.
-   Staff replies and permissions for staff who can access and reply to
    conversations.

There is no AI functionality inside KidzCorner.

### WhatsApp Assistant (new application)

The separate assistant service is responsible for:

-   Receiving and sending messages using each school's WhatsApp number.
-   Reading the school's FAQs and settings from KidzCorner.
-   Understanding parent questions and generating answers from approved
    FAQs.
-   Sending unanswered questions to KidzCorner.
-   Sending urgent messages to staff immediately.
-   Sending every message and reply to KidzCorner so conversations
    appear in the school's inbox.
-   Delivering staff replies from KidzCorner to parents through
    WhatsApp.

The two applications must communicate through a private, encrypted, and
signed connection that only KidzCorner and the assistant can use.

## 4. School Data Separation

-   Every school has its own WhatsApp Business number.
-   A message received on a school's number must use only that school's
    FAQs and settings.
-   Conversations must appear only in that school's KidzCorner account.
-   Data and conversations from different schools must not be mixed.
-   Parents with children in different schools have a separate WhatsApp
    chat with each school.
-   No school code is required from the parent because the WhatsApp
    number identifies the school.

## 5. Parent-Facing Requirements

Parents should be able to use the assistant through WhatsApp without
installing another application or logging in.

The assistant must:

-   Answer common questions 24/7 when an answer exists in the school's
    approved FAQs. Examples include school timings, holidays, admission
    process, fee due dates, uniform, transport, events, and required
    documents.
-   Reply in the language used by the parent.
-   Accept voice notes, understand the voice message, and reply with
    text.
-   When it cannot answer, tell the parent: "I've passed your question
    to the school office".
-   Pass unanswered questions to school staff for follow-up.
-   Immediately pass urgent messages to staff. Urgent topics include a
    sick or injured child, safety, bullying, and complaints. AI must not
    handle these messages.

## 6. School and Staff Features in KidzCorner

All school management activities remain inside KidzCorner. Staff use
their existing KidzCorner login.

  -----------------------------------------------------------------------
  Feature                             Requirement
  ----------------------------------- -----------------------------------
  WhatsApp settings                   Connect the school's WhatsApp
                                      number and turn the assistant on or
                                      off.

  Manage FAQs                         Add, edit, enable, or disable
                                      questions and answers. The
                                      assistant must use FAQ changes
                                      within one minute.

  Unanswered questions                Show questions the assistant could
                                      not answer. The principal can turn
                                      these questions into new FAQs.

  WhatsApp inbox                      Show all parent conversations,
                                      including conversations passed to
                                      staff. Staff can reply from
                                      KidzCorner.

  Take over a chat                    Allow a staff member to pause the
                                      assistant for one parent and reply
                                      personally.

  Office hours and holidays           Allow the school to set staff
                                      availability. Outside these hours,
                                      the assistant tells parents when to
                                      expect a reply.

  Greeting and tone                   Allow the school to configure the
                                      welcome message, response tone
                                      (formal or friendly), and reply
                                      languages.

  Who can reply                       Allow the school to choose which
                                      KidzCorner staff can view the inbox
                                      and reply.

  Basic reports                       Show the number of questions,
                                      most-asked topics, and how many
                                      questions were passed to staff.
  -----------------------------------------------------------------------

## 7. WhatsApp Number and Connection

-   Each school must have its own WhatsApp Business number. There is no
    shared number.
-   Parents should see the school's name (for example, "Sunrise Primary
    School"), not "KidzCorner".
-   Use the official WhatsApp Business Platform from Meta.
-   Do not use unofficial QR-code scanning tools.
-   Connecting a school should use Meta's guided sign-up process, which
    takes approximately 10--15 minutes.
-   If a school already uses the WhatsApp Business app with its number,
    it can continue using the app while the assistant uses the same
    number through Meta's coexistence feature.
-   A number currently using regular personal WhatsApp must first be
    moved to WhatsApp Business.
-   WhatsApp billing is per school. It may be charged to the school or
    included in the KidzCorner subscription.

## 8. Technology

Use the following technologies for the platform:

-   **Backend:** Python Flask
-   **Database:** PostgreSQL
-   **LLM:** OpenAI
-   **Messaging:** Official WhatsApp Business Platform / Meta API

## 9. Phase 1 Development Steps

Follow these steps for the initial development:

1.  Create a separate application using the tool shared for this
    project.
2.  KidzCorner integration will be done at a later stage. For now,
    define the API structure required for KidzCorner to expose and share
    school data, FAQs, and other user information with the assistant.
3.  For testing, create a basic school settings interface using Next.js
    and Tailwind CSS. The interface should allow us to add FAQs
    dynamically and configure essential school information and
    credentials.
4.  Add a messaging chat box to the same UI. Use it to send and receive
    test messages and verify the complete messaging flow.

## 10. Integration Boundary

-   The WhatsApp assistant is a separate application.
-   KidzCorner remains the source of school settings, FAQs, and other
    school/user information.
-   The assistant reads this information from KidzCorner through a
    secure connection.
-   Actual KidzCorner integration will happen later.
-   During the initial testing stage, use the basic school settings UI
    to configure the required school information and FAQs.
-   Define the API structure now so it can be used for the later
    KidzCorner integration.

------------------------------------------------------------------------

**Scope note:** This document organizes the requirements described in
the supplied *School WhatsApp FAQ Assistant -- Phase 1 Scope* PDF. It
does not add features beyond that document.
