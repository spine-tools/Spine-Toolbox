.. User Mode documentation

.. _User Mode:

*********
User Mode
*********

User Mode is a simplified interface of Spine Toolbox for running a ready-made project. The project is shown
as a workflow of cards connected by arrows, and you can run it, inspect its data and view its results.
User Mode is meant for people who use a project prepared by someone else, for example a researcher
running a model built by the team to produce scenario results.

This chapter introduces the following topics:

.. contents::
   :local:

Opening a Project
-----------------

If the application starts in User Mode, click **Open project** in the top bar and select the project folder.
The folder must contain a ``.spinetoolbox`` directory.

If you are in Developer Mode, select **View -> Switch to user mode** to continue with the current project in
User Mode. Switching is not possible while a project is being executed. To return to Developer Mode,
turn off the **User Mode** switch at the bottom of the sidebar.

When a project is opened for the first time, a short guided tour explains the main controls and the
workflow of the project. Click **Help** in the sidebar to replay the tour at any time.

Interface Overview
------------------

The sidebar on the left has the following pages:

* **Home** shows the project workflow and is where you run the project.
* **Data** lets you view and edit the databases of the project.
* **Results** shows the plots, result databases and files produced by a run.
* **Runs** shows the console output and errors of the latest run.
* **Help** starts the guided tour.

The top bar shows the name of the open project and the **Open project** and **Run project** buttons.

Workflow View
~~~~~~~~~~~~~

The **Home** page shows the project as a workflow. Each card is a step of the project, such as a database,
an input data file or a program that processes data. Arrows show how data flows from one card to the next.
Some cards may stand for a group of several steps.

You can move the cards to arrange them as you like. The arrangement is saved and restored the next time
you open the project. Use the **-**, **+** and **Fit** buttons or the mouse wheel to change the zoom level.
**Reset layout** returns the cards to their original positions.

Select a card to see its details and the actions available for it in the panel on the canvas.
Instructions written by the project author are shown in the guided tour.

Workflow Chains
---------------

A project can contain several **workflow chains**. A chain is a named part of the workflow that
serves one purpose, for example 'Prepare input data' or 'Run the model'. A chain can have a description, which
is shown above the workflow when the chain is selected.

Use the **Chain to run** menu above the workflow to choose the chain:

* Click a chain to highlight it. The cards outside the chain are dimmed.
* Hold **Ctrl** and click to highlight several chains.

  .. warning:: Run several chains together only if you know what you are doing. Most chains are designed
     to be run only by themselves.

* Click a selected chain to unselect it.

The chain that is marked *(default)* is the one shown first when the project is opened.
If no chains have been defined, the whole workflow is shown and run.

Running the Project
-------------------

The button in the top bar runs the project:

* **Run project** runs all steps of the selected chain(s), or the whole workflow if no chain is selected.
* **Run selected** runs only the cards you have selected. Cards that are outside of the selected chain
  are not run. Hold **Ctrl** to select several cards.
* **Stop** appears while the run is in progress. Click it to stop the run.

The cards show the progress of the run: the card that is being executed is highlighted, and a card that has
finished or failed gets a status badge. The latest line of output is shown in a banner during the run, and the
full output is available on the **Runs** page. When the run ends, a message tells whether it finished
successfully, was stopped or failed.

You cannot start another run or switch to Developer Mode while a run is in progress.

Choosing Scenarios and Alternatives
-----------------------------------

Connection lines that carry data from a database can have a **scenario** or **alternative** filter. This is shown
as a badge with the letter **S** (scenario) or **A** (alternative) on the connection line. Click the badge to
choose which scenarios or alternatives are used in the run.

Scenarios are made from the input data and appear on the connection lines that lead from the input data
onwards. Alternatives appear only on the connection lines after a tool has processed the data, that is, on the
lines that carry result data. Choose the alternatives when you run the part of the workflow that processes the
result data.

An **alternative** is a set of parameter values in a database. For example, the prices of a product can have a
usual value in the *Base* alternative and a higher value in a *bad_harvest* alternative.
A **scenario** is a dataset composed of alternatives that form a meaningful whole, for example *high_price*,
*low_price* or *coal_and_wind*. The scenario you choose decides which data is passed on to the tools.
See :ref:`Scenarios and alternatives` for more.

If nothing is chosen for a filter, the badge and the top bar show a red warning. The unchecked scenarios
are skipped, so choose the ones you need before you run the project.

Viewing and Editing Data
------------------------

The **Data** page contains the **Spine Database Editor**. Choose a database from the **Database** menu to view
its data. See :ref:`Spine db editor` for how to view, edit and commit data.

Database
~~~~~~~~

Selecting a database card on the **Home** page shows further actions in its panel:

* **Save copy...** saves a copy of the database file.
* **Change file...** copies the selected database file to the database folder of the project and uses the copy
  instead of the current database. The original file stays untouched, even if it is somewhere else, for example
  in a template folder.
* **Purge database...** removes the data from the database.

Data Connection
~~~~~~~~~~~~~~~

Selecting a data file card shows the path of the file and a **Change file...** button. It makes the card use
another file. The file is not copied, and the previous file is left unchanged.

.. warning:: **Purge** and **Change file** modify the data of your project. Make a copy of important data
   first.

Different chains can write to the same database. If a database still holds the data written by another chain,
a warning icon appears on its card. Before you run a chain that writes to that database, User Mode asks whether
to purge the old data first (**Purge and run**), keep it (**Run without purging**) or cancel the run.
Old data left in the database may not match the inputs of the chain you are running.

Viewing Results
---------------

The **Results** page shows what the latest run of the selected chain produced. It has four tabs:

* **Plots** shows the plots and images created by the run. Click **Save** to keep a plot in the project
  or **Save as...** to save it as an image file. **Saved** lists the plots you have saved. You can filter
  them by chain and run, search them by name and delete them.
* **Results** shows the result databases of the run in the Database Editor.
* **Files** lists the files exported by the run. **Open file** opens a file, and **Open folder** opens its folder.
* **All databases** opens every Data Store that is marked as a result database in the project, not only
  those written by the latest run. All of them are open at the same time, each in its own tab of the
  Database Editor.

Debugging a Failed Run
----------------------

When a step fails, its card is marked with a red cross and the top bar says that the execution failed.
To find out why:

#. Click the red cross on the card, or select the card and click **View error log**.
   The log shows the messages and output captured from that step. For a group card, the log tells which step
   of the group failed.
#. Open the **Runs** page to read the output of the whole run.
#. Fix the cause, for example by checking the input data and the scenarios, and run again.

Errors can be quite cryptic, and what helps depends on the cause. If you cannot solve the problem yourself,
send the error log and the output on the **Runs** page to the author of the project, or try an AI tool
for debugging.

Limitations
-----------

User Mode is designed for running projects, not for building them. In User Mode you cannot:

* add, remove or rename steps, or change the connections between them;
* edit the settings of a step or its specification;
* change which steps are shown, or create or edit workflow chains and their descriptions.

To do these, use Developer Mode. Also note that User Mode shows the project as saved on disk. Unsaved changes
of Developer Mode are not visible, so you are asked to save before you switch to User Mode.
