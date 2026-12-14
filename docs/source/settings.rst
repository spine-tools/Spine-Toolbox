.. Settings form documentation

.. |open-folder| image:: ../../spinetoolbox/ui/resources/menu_icons/folder-open-solid.svg
   :width: 16

.. |share| image:: ../../spinetoolbox/ui/resources/share.svg
   :width: 16

.. _Settings:

********
Settings
********

You can open Spine Toolbox settings from the main window menu :menuselection:`File --> Settings...`, or by
pressing :kbd:`Ctrl+,`. Settings are categorized into five tabs: *General*, *Tools*, *Db editor*, *Spec. editors*
and *Engine*. In addition to application settings, each project item has user-adjustable properties
(see :ref:`Project Items`). See also :ref:`configuring tool execution` for more information.

.. contents::
   :local:

General Settings
----------------

.. image:: img/settings/settings_general.png
   :align: center

The General tab contains the general application settings.

Settings in the **Main** group:

- **Custom open project dialog** If checked, the application uses a special-purpose dialog when opening a project. If
  left unchecked, the operating system's default dialog is used.

- **Delete data when project item is removed from project** Check this box to delete the project item's data when the
  item is removed from the project. This means that the *project item directory* and its contents will be deleted from
  your hard drive. You can find the project item directories from the `<proj_dir>/.spinetoolbox/items/` directory,
  where `<proj_dir>` is your current project directory.

- **Open previous project at startup** If checked, the application opens the project that was open the last time the
  application was closed. If left unchecked, application starts without a project open.

- **Always confirm exit** If checked, a confirmation dialog is always shown before exiting. If unchecked, application
  exits without prompt when there are no unsaved changes.

- **When there are unsaved changes at exit** The combo box chooses what to do with unsaved changes when the application
  exits.

- **Work directory** Directory used by Tools for processing files. If left empty, the default location is shown as
  placeholder text.

- **Open work directory** button opens the directory in the system's file browser.

- **Delete files** Deletes all files and folders inside the work directory. Make sure to do this every now and then
  since the files may take up a lot of disk space.

Settings in the **UI** group:

- **Color toolbar icons** Check this box to give some color to the otherwise black toolbar icons.

- **Color properties widgets** Check this box to make the backgrounds of Project item properties widgets more colorful.

- **Curved links** Controls the look of the arrows on **Design View**.

- **Drag to draw links** When checked, the mouse button needs to be pressed while drawing links between project items.
  If unchecked, single clicks at link source and destination connector slots suffice.

- **Prevent items from overlapping** When checked, other project items can be pushed away when moving an item around
  the **Design View**. If left unchecked, items can be piled on top of each other.

- **Rounded items** Check this box to round the corners of otherwise rectangular project items.

- **Show date and time in Event Log messages** If checked, every **Event Log** message is prepended with a date and
  time 'tag'.

- **Smooth zoom** Controls the way zooming (by using the mouse wheel) behaves in **Design View** and in
  **Spine DB Editor**. Controls if the zoom in/out is continuous or discrete. On older computers, smooth zoom is not
  recommended because it may be slower.

- **Background** Has some pattern options for the background of the **Design View**. Clicking on the square next to
  'Color' lets you choose the pattern's color.

- **Link flash speed** This slider controls the speed of the link animation on **Design View** when execution is
  ongoing.

- **Light/dark theme** Controls the application's color theme and overall appearance.

Settings in the **Danger zone** group:

- **Reset settings to factory defaults** Resets all application settings to their default values. Spine Toolbox
  automatically shuts down for the changes to take effect.

Tools Settings
--------------

The Tools tab contains settings for external tools. See also :ref:`configuring tool execution` for more information
and examples about these settings.

.. image:: img/settings/settings_tools_default.png
   :align: center

Settings in the **Python** group:

These settings define the default execution settings for Python Tools. You can override these settings for individual
Tools from the **Tool Properties** tab.

- **Default execution method** Set the execution method for Python Tools: Python interpreter or Jupyter kernel.

- **Default Python interpreter** The path to the interpreter when the execution method is set to Python interpreter.
  The first item in the list is the Python interpreter that was used to launch Spine Toolbox.

- **Add Existing Python** Opens a file browser for adding a Python interpreter to Spine Toolbox. Note that you can also
  add Python interpreters from virtual environments.

- **Default Python Jupyter kernel** Set the Jupyter kernel when the execution method is set to Jupyter kernel.

- **Manage Python kernels** Opens a wizard for creating a Python Jupyter kernel.

Settings in the **Julia** group:

These settings define the default execution settings for Julia Tools. You can override these settings for individual
Tools from the **Tool Properties** tab.

- **Install Julia** Opens a wizard for installing the latest Julia version on your system using the **jill** package.
  You can also install Julia by following the official installation instructions at julialang.org. This wizard simply
  provides an alternative installation method.

- **Add/Update SpineOpt** Opens a wizard for installing **SpineOpt**. The wizard lets you select the Julia executable
  and environment where **SpineOpt** will be installed. You can also use the wizard to update an existing **SpineOpt**
  installation. Note that you can alternatively perform the installation manually by following the instructions in the
  official **SpineOpt** documentation.

- **Default execution method** Set the execution method for Julia Tools: Julia executable & environment or Jupyter
  kernel.

- **Default Julia executable** The path to the executable when the execution method is set to
  Julia executable & environment. The first item in the list is the Julia executable found in your system PATH, if
  available.

- **Add Existing Julia** Opens a file browser for adding a Julia executable from your system to Spine Toolbox.

- **Default Julia environment** Set the environment when the execution method is set to Julia executable & environment.

- **Add Julia environment** Opens a file browser for adding a Julia project folder to Spine Toolbox. Note that you can
  also add empty folders if you want to start a new Julia project.

- **Default Julia Jupyter kernel** Set the Jupyter kernel when the execution method is set to Jupyter kernel.

- **Manage Julia kernels** Opens a wizard for creating a Julia Jupyter kernel.

Settings in the **GAMS** group:

- **GAMS executable** Set the path to the GAMS executable used for executing GAMS Tools. If GAMS is available in your
  system PATH, it will be used automatically. You can also choose a different GAMS executable by clicking
  the |open-folder| button. See the :ref:`GAMS <gams>` section for more information.

Settings in the **Conda** group:

- **Conda executable** Set the path to your Conda executable to use Conda Jupyter kernels. Compatible Conda kernels are
  automatically added to the Jupyter kernel lists when this setting points to a valid Conda executable. See
  the :ref:`Conda Environments <conda-environments>` section for more information.

.. _DB editor settings:

Db editor Settings
------------------

.. image:: img/settings/settings_db_editor.png
   :align: center

This tab contains settings for the Spine Database editor. The same settings can be accessed directly from the Database
editor itself.

Settings in the **General** group:

- **Commit session before closing** This checkbox controls what happens when you close a  database editor which has
  uncommitted changes. When this is unchecked, all changes are discarded without notice. When this is partially
  checked (default), a message box warning you about uncommitted changes is shown. When this is checked, a commit
  message box is shown immediately without first showing the warning message box.

- **Show undo notifications** Checking this will show undo notification boxes in the editor every time something
  undoable happens. Unchecking hides the notifications.

Settings in the **Entity tree** group:

- **Sticky selection in entity trees** Controls how selecting items in the Spine Database Editor's **Entity Tree**
  using the left mouse button works. If checked, multiple selection is enabled and pressing :kbd:`Ctrl` enables
  single selection. If unchecked, single selection is enabled and pressing **Ctrl** enables multiple selection.

Settings in the **Entity graph** group:

- **Auto-expand entities** This checkbox controls which N-D entities are automatically shown on the Graph view. If
  checked, all N-D entities that are related to the selection are included automatically. If unchecked, only N-D
  entities that have all the elements visible in the graph are shown automatically.

- **Merge databases** If checked, Graph view will combine all databases that are open on the same table into a single
  graph if they contain common entity nodes. If unchecked, a separate graph will be drawn for each database.

- **Snap entities to grid** Makes entity placement snap to a grid instead of allowing arbitrary positions.

- **Smooth zoom** Checking this enables smooth zoom on the Graph view.

- **Smooth rotation** Checking this enables smooth rotation on the Graph view.

- **Max. entity dimension count** Defines a cutoff for the number of dimensions an entity can have and still be drawn.

- **Number of build iterations** Defines the maximum number of iterations the layout generation algorithm can make.

- **Minimum distance between nodes (%)** Used for setting the ideal distance between entities in the graph.

- **Decay rate of attraction with distance** The higher this number, the lesser the attraction between distant vertices
  when drawing the graph.

Spec. editor Settings
---------------------

.. image:: img/settings/settings_specification_editors.png
   :align: center

The Spec. editor tab contains common settings for all specification editors.

- **Save specification before closing** If checked, specification editors will save the specification automatically at
  exit. If partially checked, the editors will prompt what to do explicitly. If unchecked, no prompts will be shown
  and all changes will be lost when closed.

- **Show undo notifications** Checking this will show undo notification boxes in the editor every time something
  undoable happens. Unchecking hides the notifications.

Engine settings
---------------

.. image:: img/settings/settings_engine.png
   :align: center

The Engine settings tab contains settings for Spine Engine.

- **Maximum number of concurrent processes** This sets a limit on how many concurrent processes the Engine can
  launch. *Unlimited* means that there is no upper limit. With no limit on concurrent processes the execution never
  stalls waiting for processes to finish. It may, however, consume all system's resources.
  *Limit to available CPU cores* sets the upper limit to the number of cores on the system. Finally, exact upper
  limit can be set by the *User defined limit* spin box.

- **Maximum number of open consoles** This sets a limit on how many concurrent Python or Julia consoles there can be
  running at the same time. Note that this is a separate limit from the number of concurrent processes above.
  *Unlimited* means that there is no upper limit. With no limit on open consoles the execution never stalls waiting
  for a console to become free. It may, however, consume all system's resources. *Limit to available CPU cores* sets
  the upper limit to the number of cores on the system. Finally, exact upper limit can be set by the
  *User defined limit* spin box.

- **Remote execution** This group is for executing workflows on a remote Spine engine. You can find instructions on
  how to set it up in :ref:`Spine Engine Server`.

Application preferences
-----------------------
Spine Toolbox remembers the size, location, and placement of most of the application windows from the previous
session (i.e. when closing and restarting the app).

Where are the application settings stored?
------------------------------------------
Application settings and preferences (see above) are saved to a location that depends on your operating system. On
Windows, they are stored in the registry key ``HKEY_CURRENT_USER\Software\SpineProject\Spine Toolbox``. It is safe to
delete this key if you want to reset Spine Toolbox to its factory-default settings. Alternatively, use the
**Reset settings to factory defaults** button in the **General** tab.
