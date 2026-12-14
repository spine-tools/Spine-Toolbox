.. Tool specification editor documentation

.. |folder_open| image:: ../../spinetoolbox/ui/resources/menu_icons/folder-open-regular.svg
   :width: 16
.. |folder_open_solid| image:: ../../spinetoolbox/ui/resources/menu_icons/folder-open-solid.svg
   :width: 16
.. |file-regular| image:: ../../spinetoolbox/ui/resources/file-regular.svg
   :width: 16
.. |play-all| image:: ../../spinetoolbox/ui/resources/menu_icons/play-circle-solid.svg
   :width: 16
.. |play-selected| image:: ../../spinetoolbox/ui/resources/menu_icons/play-circle-regular.svg
   :width: 16

.. _Tool specification editor:

*************************
Tool Specification Editor
*************************

This section describes how to make a new Tool specification and how to edit existing Tool specifications.

.. contents::
   :local:

Creating and Editing a Tool Specification
-----------------------------------------

Tool specifications define how Julia, Python, GAMS, and executable scripts are executed in Spine Toolbox. You can
open the Tool specification editor in several ways. One way is to click the **New specification** button in the
Toolbar and then select the **Tool** button from the popup menu.

.. image:: img/tool_spec_editor/new_specification_button.png
   :align: center
   :width: 40%

The **Tool Specification Editor** opens:

.. image:: img/tool_spec_editor/tool_specification_editor_blank.png
   :align: center
   :width: 90%

Start by giving the Tool specification a name. Then select its type. You can choose one of four specification
types: **Julia**, **Python**, **GAMS**, or **Executable**. You can also provide a description explaining the
purpose of the Tool specification.

The Tool specification type determines how the specification is executed. The actual execution environment is
selected separately for each Tool item that uses the Tool specification. See :ref:`Configuring Tool Execution`
for details.

The **Main program file** is the script or executable that will be
launched when the Tool is executed. You can create a new main program file by pressing the |file-regular| button,
or you can browse to find an existing main program file by pressing the |folder_open| button.

Command line arguments can be appended to the actual command that
Spine Toolbox executes in the background. For example, you may have a Windows batch file called ``do_things.bat``,
which accepts command line arguments ``a`` and ``b``.
Entering ``a b`` in the **Command line arguments** field in the Tool Specification Editor is equivalent
to running the batch file from a command prompt with the command ``do_things.bat a b``.

.. tip:: Another way to pass arguments to a Tool is to write them into the **Command line arguments**
   list in the **Properties** dock widget. There you can rearrange existing arguments and select resources provided
   by other project items as arguments..

   Unlike the arguments defined in the Tool Specification Editor, the arguments in **Properties** are specific to each
   Tool item.

The **Additional program files** list contains files that the main program requires in order to run. You can add
individual files the same way as with the main program file or whole directories at once by pressing the
|folder_open_solid| button.

The **Input files** list contains input data files that the program requires in order to execute. You can also add
directories and subdirectories. Wildcards are *not* supported (see **Optional input files**).

Examples:

- ``data.csv`` -> The file is copied to the same work directory as the main program
- ``input/data.csv`` -> Creates directory ``input/`` to the work directory and copies file ``data.csv`` there
- ``output/`` -> Creates an empty directory ``output/`` into the work directory

**Optional input files** are files that may be used by your program if they are found. Unix-style wildcards
``?`` and ``*`` are supported.

Examples:

- ``data.csv`` -> If found, the file is copied to the same work directory as the main program
- ``\*.csv`` -> All found ``.csv`` files are copied to the same work directory as the main program
- ``input/data_?.dat`` -> All found files matching the pattern ``data_?.dat`` are copied into ``input/`` directory in
  the work directory.

**Output files** are files that will be archived into a timestamped result directory inside the Tool's data directory
after the Tool specification has finished execution. Unix-style wildcards ``?`` and ``*`` are supported.

Examples:

- ``results.csv`` -> The file is copied from work directory into results directory
- ``\*.csv`` -> All ``.csv`` files from work directory are copied into results directory
- ``output/*.gdx`` -> All GDX files from the work directory's ``output/`` subdirectory will be copied into ``output/``
  subdirectory in the results directory.

Remember to save the Tool specification when you are happy with its contents by using the **Save** button in the
hamburger menu or by pressing :kbd:`Ctrl+S`. You will see a message in the **Event Log** (in the app main window),
specifying the path of the saved specification file. Tool specifications are stored as JSON files with the ``.json``
extension. The storage location can be changed by pressing **[Change]**. You must also save the project
(:kbd:`Ctrl+S`) to make the new Tool specification part of the project.

.. tip:: Only *name*, *type*, and either *main program file* or *command* fields are required to make a Tool
   specification. The other fields are optional.

Here is a minimal Tool specification for a Julia script *script.jl*.

.. image:: img/tool_spec_editor/minimal_julia_tool_specification.png
   :align: center
   :width: 90%

After saving the specification, it appears in the Toolbar and can be assigned to Tool items in the project.

.. image:: img/tool_spec_editor/toolbar_with_one_tool_specification.png
   :align: center
   :width: 30%

To edit the Tool specification, right-click on its name and select **Edit specification** from the context menu.

You are now ready to use the Tool specification in a workflow. Either assign it to an existing Tool item in the
**Design View** or drag the Tool specification from the Toolbar into the **Design View** to create a new Tool item.
Then click |play-all| or |play-selected| to start execution.

Input & Output Files in Practice
--------------------------------

The file names can be either hard coded or not. For example, you could have a script that requires (hard coded
in the script) a file ``input.dat`` and optionally works with a bunch of files that are expected to have the
``.csv`` extension. In that case you would define

- ``input.dat`` as an Input file
- ``*.csv`` as Optional input files

The **Output files** work similarly; you can hard code the entire file name or use wildcards for
**Optional output files**.

When specifying the **Input** and **Output files** in the Specification editor, Toolbox will copy the files to the Tool's
work directory when the Tool is executed, so they are available for the script in a known location. Note, that you
can specify subdirectories for the files as well. These will be relative to the work directory.

These options expect some level of hard-coding: file names, or at least file extensions as well as relative
locations to the work directory need to be known when writing the Tool Spec script.

There is another, more general way to provide input files to the script that does not require any kind of hard
coding: *command line arguments*. You can set them up in the **Tool Properties** tab. For example, in the project
below, a Data connection provides input files for the workflow. The files are visible in the
**Available resources** list in **Tool Properties** and have been *dragged and dropped* into the
**Tool arguments** list in the **Command line arguments** section.

.. image:: img/tool_spec_editor/dragging_command_line_args.png
   :align: center
   :width: 90%

Now, the Python script can access the files using something like::

    import sys
    file_path1 = sys.argv[1]
    file_path2 = sys.argv[2]

Alternatively, command line arguments can be parsed using the ``argparse`` module.
