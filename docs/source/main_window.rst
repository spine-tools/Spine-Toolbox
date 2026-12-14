.. Main Window documentation
   Created 16.1.2019

.. |play-all| image:: ../../spinetoolbox/ui/resources/menu_icons/play-circle-solid.svg
            :width: 16
.. |play-selected| image:: ../../spinetoolbox/ui/resources/menu_icons/play-circle-regular.svg
            :width: 16
.. |stop| image:: ../../spinetoolbox/ui/resources/menu_icons/stop-circle-regular.svg
            :width: 16
.. |trash| image:: ../../spinetoolbox/ui/resources/menu_icons/trash-alt.svg
            :width: 16

.. _Main Window:

***********
Main Window
***********
This section describes the main components of the application window.

.. image:: img/main_window/main_window.png
   :align: center

The application main window contains four dock widgets (**Design View**, **Properties**, **Event Log**,
and **Console**), a **Toolbar**, and a menu bar.

The **Design View** displays the workflow graph. The **Properties** dock widget shows the properties of the currently
selected item. The **Event Log** displays messages related to user actions and item execution. The **Console** dock
widget provides access to the consoles associated with executing items.

The left side of the **Toolbar** contains the available :ref:`Project item <Project Items>` types. New items can be
added to the project by dragging them from the toolbar into the **Design View**. The toolbar also contains a button
for creating Specifications and controls for running workflows. The |play-all|
button executes all workflows in the project in parallel. The |play-selected| button executes only the selected
workflow items. The |stop| button stops the current execution.

.. tip::

   You can configure the Python and Julia environments used by Spine Toolbox in :menuselection:`File --> Settings...`.

The main window layout is customizable. Dock widgets and the toolbar can be moved, rearranged, resized, hidden,
and restored as needed.

.. note::

   To restore all dock widgets to their default locations, select **View -> Dock Widgets -> Restore Dock Widgets**.
