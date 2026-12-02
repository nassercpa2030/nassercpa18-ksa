=====================
Nexa Contract Renewal
=====================

Follow every employee contract that is about to end, for Odoo 18.0 (Community
or Enterprise). Free and open source (LGPL-3).

* **Reminder**: one email to HR when a running contract ends within the notice
  period (6 weeks by default, set per company).
* **Dashboard**: the contracts ending soon with the days left, the person in
  charge and the renewal steps, with filters and an Excel export.
* **Steps**: appraisal, meeting, then the decision. Steps cannot be skipped;
  the appraisal and meeting steps can be switched off.
* **Renewal in one step**: the end date of the same contract is extended.
* **Not renewed**: optionally registers the departure with the standard
  Departure wizard of Odoo.
* **History**: one renewal per contract and end date, with on time / late
  indicators, pivot view and Excel export.

Requirements
============

* Odoo 18.0, with the Employees and Contracts applications (``hr``,
  ``hr_contract``).
* No Python package to install, no external service.

Installation
============

1. Copy the ``nexa_contract_renewal`` folder into your addons path.
2. Restart Odoo and update the apps list.
3. Install **Nexa Contract Renewal**.

Configuration
=============

**Settings > Employees > Contract Renewal**:

* *Renewal notice*: number of weeks before the end date, and the email
  addresses of the reminder (empty: the HR Responsible of the contract).
* *Persons in charge*: the departments and the employees that can follow a
  renewal or lead the meeting (both empty: the employees whose user is an
  Employees Officer).
* *Appraisal Step* and *Meeting Step*: switch off the steps you do not use.

The menus and the dashboard are for the **Contracts: Administrator** role.

Usage
=====

1. **Employees > Renewals > Contracts Ending Soon**: the running contracts
   that end within the notice period and have no following contract.
2. Assign a person in charge, then record each step from the card (or from
   the **Renewal Step** button of the contract).
3. **Renewed**: enter the new end date; the contract is extended and the
   renewal is closed. The new end date starts a new renewal later on.
4. **Not renewed**: the contract runs until its end date, or the departure is
   registered now (the employee is archived, as with the standard wizard).
5. **Employees > Renewals > Renewal History**: list, pivot and Excel export.

Good to know
============

* The module only adds menus, a dashboard, buttons on the contract and a
  settings block. The standard contract reminder, the contract states and the Departure
  wizard of Odoo keep working as before.
* The reminder is sent once per contract and end date by the scheduled action
  *Contract Renewal: Send Reminders* (daily). Outgoing emails need a
  configured mail server.

Support
=======

halo@nexacoresolution.id

License
=======

GNU Lesser General Public License v3 (LGPL-3). See the ``LICENSE`` file.

Copyright (c) 2026 NexaCore Solution.
