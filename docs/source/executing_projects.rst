.. Executing Projects documentation
   Created 16.1.2019

.. |play-all| image:: ../../spinetoolbox/ui/resources/menu_icons/play-circle-solid.svg
            :width: 16
.. |play-selected| image:: ../../spinetoolbox/ui/resources/menu_icons/play-circle-regular.svg
            :width: 16
.. |stop| image:: ../../spinetoolbox/ui/resources/menu_icons/stop-circle-regular.svg
            :width: 16

.. _Executing Projects:

******************
Executing Projects
******************

This section describes how Spine Toolbox executes projects and how resources are passed between
project items during execution.

Projects are executed by clicking Execute Project |play-all| in the Toolbar. Spine Toolbox determines
the execution order from the connections between project items and executes items when their required
predecessors have completed successfully. An ongoing execution can be stopped using Stop |stop|.

Executing Selected Items
========================

You can also execute only selected items by selecting them in the Design View and clicking Execute Selected
|play-selected|.

You can select multiple project items by holding the :kbd:`Ctrl` key and clicking the desired items,
or by drawing a selection rectangle in the **Design View** by dragging with the left mouse button pressed.

Execution Graphs
================

A project is composed of project items and connections (yellow arrows) shown in the **Design View**.
Together they form one or more execution graphs. Spine Toolbox represents each execution graph as a
**Directed Acyclic Graph (DAG)**, where project items are *nodes* and connections are *edges*.
The DAG is traversed using a breadth-first search algorithm.

Rules for execution graphs:

1. A single project item without any connections forms a valid graph.
2. All connected project items belong to the same graph, regardless of connection direction.
3. Ordinary cyclic connections are not allowed. To create iterative workflows,
   use the loop constructs described in :ref:`Links and Loops`.

Graphs that cannot be resolved into a valid execution order are marked as invalid and are skipped during execution.

Here is an example project with three DAGs.

.. image:: img/executing_projects/example_dags.png
   :align: center

- **DAG 1**

  - Items: **a**, **b**, **c**, **d**
  - Connections: **a**-**b**, **a**-**c**, **b**-**d**, **c**-**d**

- **DAG 2**

  - Items: **e**, **f**
  - Connections: **e**-**f**

- **DAG 3**

  - Items: **g**
  - Connections: None

The numbers in the upper-left corner of each item show its **execution rank**. Execution ranks indicate the earliest
stage at which an item can be executed. Items with the same rank can be executed in any order because they do not
depend on each other.

For DAG 1, execution begins with **a**. Items **b** and **c** may execute in either
order because they have the same execution rank. Item **d** executes last because it
depends on both **b** and **c**.

DAG 2 executes in the order **e->f**, while DAG 3 consists of the single item **g**.
The three DAGs are executed independently. The order in which the DAGs are processed is not defined,
so execution ranks are calculated separately for each DAG and therefore start from 1 in every DAG.

The terms *predecessor* and *successor* refer to project items upstream and downstream of another item.
A *direct predecessor* is immediately upstream of an item, while a *direct successor* is immediately downstream.

In DAG 1, the successors of **a** are **b**, **c**, and **d**.
The direct successor of **b** is **d**.
The predecessor of **b** is **a**, which is also its direct predecessor.

After you press the |play-all| button, you can follow the progress and the current executed item in the **Event Log**.
**Design View** also animates the execution.

Invalid Execution Graphs
========================

Items belonging to an invalid DAG are marked with an X instead of an execution rank. Such DAGs are skipped
during execution. The image below shows an invalid execution graph where the items form an ordinary cycle.
To create iterative workflows, use the loop constructs described in :ref:`Links and Loops`.

.. image:: img/executing_projects/dag_broken.png
   :align: center


Resource Propagation
====================

When a project item is executed, it can provide resources to its direct successors through project connections.

For example, a Data Connection containing ``data.csv`` makes that resource available to connected successor items.
Tools can then use the resource as an input file, command-line argument, or other execution resource.

Example Workflow
================

Once you have created at least one Tool specification, you can execute a Tool as part of a DAG.
The Tool specification defines the process executed by the Tool project item. As an example, below
we have two project items; **Data files** Data Connection and **Julia model** Tool connected to each other.

.. image:: img/executing_projects/execution_data_connection_selected.png
   :align: center

In this example, **Data files** has a single file reference ``data.csv``.
Data Connections make their files visible to direct successors and thus the connection between **Data files**
and **Julia model** provides ``data.csv`` to the latter.

Selecting the **Julia model** shows its properties in the **Tool Properties** dock widget.

.. image:: img/executing_projects/execution_julia_tool_selected.png
   :align: center

The Tool Properties widget contains additional execution settings such as execution location,
console reuse, logging, and result archive configuration.
For details, see :ref:`Configuring Tool Execution`.

When **Data files** executes, it provides ``data.csv`` to its direct successors.
Since **Julia model** is connected as a successor, the file becomes available to the Tool.

When **Julia model** executes, it checks whether the resources required by its Tool specification
are available from already executed predecessor items. Because ``data.csv`` has been provided by a predecessor
item, execution succeeds and the Julia script starts.

If the connection were reversed, or if no connection existed, the Tool would not receive ``data.csv`` and execution
would fail.
