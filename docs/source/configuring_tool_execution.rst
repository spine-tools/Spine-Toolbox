.. Configuring Tool Execution

.. |browse| image:: ../../spinetoolbox/ui/resources/menu_icons/folder-open-solid.svg
            :width: 16
.. |play| image:: ../../spinetoolbox/ui/resources/menu_icons/play-circle-solid.svg
            :width: 16
.. |stop| image:: ../../spinetoolbox/ui/resources/menu_icons/stop-circle-regular.svg
            :width: 16

.. _configuring tool execution:

**************************
Configuring Tool Execution
**************************

This section describes how Tool execution is configured in Spine Toolbox, including execution methods, Jupyter
kernels, GAMS integration, and Executable Tools.

Please also see :ref:`spineopt installation guide` and
:ref:`Executing Projects`.

.. contents::
   :local:

Tool execution and output
*************************

When a Tool is executed, Spine Toolbox captures its output and displays it within the application.

Python and Julia Tools open a Console in the **Console** dock widget. Tool output, including error messages, is
displayed there regardless of whether the Tool is executed using an interpreter, executable, or Jupyter kernel.

GAMS Tools and Executable Tools do not open an interactive Console. Instead, their standard output and error output
are displayed in the **Event Log** dock widget.

Global execution settings
*************************

+-----------------+--------------------------------------------+
| Tool type       | Supported execution methods                |
+=================+============================================+
| Python Tool     | Python interpreter, Jupyter kernel         |
+-----------------+--------------------------------------------+
| Julia Tool      | Julia executable & environment,            |
|                 | Jupyter kernel                             |
+-----------------+--------------------------------------------+
| GAMS Tool       | GAMS executable                            |
+-----------------+--------------------------------------------+
| Executable Tool | Direct execution, shell command            |
+-----------------+--------------------------------------------+

Only Python and Julia Tools support multiple execution methods. GAMS Tools and Executable Tools use the execution
settings configured for their respective Tool types.

Execution settings can be configured globally on the **Tools** page in :menuselection:`File --> Settings...`.

.. image:: img/settings/settings_tools_default.png
   :align: center
   :scale: 50

These settings define the default execution method and associated execution options for each Tool type.

Overriding global execution settings
************************************

Python and Julia Tools can override the global execution settings.

In **Tool Properties**, the **Execution method** setting determines whether the Tool uses the global execution
settings or a Tool-specific execution method and configuration.

For Python Tools, the following options are available.

.. figure:: img/execution_methods/tool_properties_python_default_cropped.png
   :width: 350px
   :align: center

   Python Tool using the global execution settings.

.. figure:: img/execution_methods/tool_properties_python_override_interpreter_cropped.png
   :width: 350px
   :align: center

   Python Tool overriding the global execution settings by selecting a specific Python interpreter.

.. figure:: img/execution_methods/tool_properties_python_override_kernel_cropped.png
   :width: 350px
   :align: center

   Python Tool overriding the global execution settings by selecting a specific Jupyter kernel.

Similar options are available for Julia Tools.

.. figure:: img/execution_methods/tool_properties_julia_default_cropped.png
   :width: 350px
   :align: center

   Julia Tool using the global execution settings.

.. figure:: img/execution_methods/tool_properties_julia_override_executable_cropped.png
   :width: 350px
   :align: center

   Julia Tool overriding the global execution settings by selecting a specific Julia executable and project.

.. figure:: img/execution_methods/tool_properties_julia_override_kernel_cropped.png
   :width: 350px
   :align: center

   Julia Tool overriding the global execution settings by selecting a specific Jupyter kernel.

Python
******

Python interpreter
------------------

When the **Python interpreter** execution method is selected, Spine Toolbox executes the Tool using the configured
Python interpreter.

Python interpreters can be managed on the **Tools** page in :menuselection:`File --> Settings...`. To add a Python
interpreter, click **Add Existing Python** and select a specific ``python.exe`` from your system. You can also
select Python interpreters from virtual environments.

To remove a Python interpreter from the list, right-click it and select **Remove from list**. This does not uninstall
Python; it only removes the interpreter from Spine Toolbox's configuration.

Jupyter Kernel
--------------

Executing Python Tools using a Jupyter kernel requires a kernel specification to be installed for the Python
environment you want to use. These kernel definitions are referred to as kernel specifications (kernel specs). Kernel
specs can be installed manually or created using the **Python Kernel Manager** available on the **Tools** page
in :menuselection:`File --> Settings...`.

Open the Python Kernel Manager by clicking the **Manage Python Kernels** button.

.. image:: img/execution_methods/python_kernel_manager_page1.png
   :align: center
   :width: 55%

The first page of the wizard allows you to select the Python interpreter for which the kernel specification will be
created. After selecting an interpreter, click the **Make kernel python-x.x** button, where ``python-x.x`` corresponds
to the selected Python version.

.. image:: img/execution_methods/python_kernel_manager_page1_filled.png
   :align: center
   :width: 55%

If a kernel with the same name already exists, Spine Toolbox asks whether you want to overwrite the existing kernel
specification. On the next page, if the selected Python environment does not already have the **ipykernel** package
installed, Spine Toolbox asks for permission to install it. The wizard then creates the Jupyter kernel
specification and displays the installation progress.

.. image:: img/execution_methods/python_kernel_manager_page2.png
   :align: center
   :width: 55%

Wait until the installation completes successfully.

.. image:: img/execution_methods/python_kernel_manager_page_success.png
   :align: center
   :width: 55%

Close the wizard and return to the **Tools** page in :menuselection:`File --> Settings...`. The newly created kernel
will be available in the **Python Jupyter Kernel** field and can be selected as the default kernel for Python Tools
that use the **Jupyter kernel** execution method. If a required kernel is not available, or if you need to recreate
a kernel specification, you can use the **Python Kernel Manager** again.

Advanced users who prefer to install or manage kernel specifications manually should refer to the official Jupyter
and **ipykernel** documentation.

.. important::

   If your Tool depends on **spinedb_api** or other Python packages, those packages must be installed in the Python
   environment associated with the selected Jupyter kernel.

.. note::

   Jupyter kernels make it possible to execute Python Tools using a different Python installation or virtual
   environment than the one configured as the default Python interpreter in Spine Toolbox.

.. note::

   Executing Python Tools through Jupyter kernels supports a wide range of Python versions. This can be useful when
   incorporating legacy Python scripts into a Spine Toolbox workflow.

Julia
*****

Julia executable & environment
------------------------------

When the **Julia executable & environment** execution method is selected, Spine Toolbox executes the Tool using the
configured Julia executable and Julia environment.

Julia executables and environments can be managed on the **Tools** page in :menuselection:`File --> Settings...`.

To add a Julia executable, click **Add Existing Julia** and select the Julia executable from your system.

To remove a Julia executable from the list, right-click it and select **Remove from list**. This does not uninstall
Julia; it only removes the executable from Spine Toolbox's configuration.

Jupyter Kernel
--------------

Executing Julia Tools using a Jupyter kernel requires a kernel specification to be installed for the Julia environment
you want to use. These kernel definitions are referred to as kernel specifications (kernel specs). Kernel specs can
be installed manually or created using the **Julia Kernel Manager** available on the **Tools** page
in :menuselection:`File --> Settings...`.

Open the Julia Kernel Manager by clicking the **Manage Julia Kernels** button.

.. image:: img/execution_methods/julia_kernel_manager_page1.png
   :align: center
   :width: 55%

The first page of the wizard allows you to select the Julia executable and Julia project for which the kernel
specification will be created. The selected Julia project determines which packages are available when the kernel is
used. After selecting the desired settings, click **Make kernel**.

.. image:: img/execution_methods/julia_kernel_manager_page1_filled.png
   :align: center
   :width: 55%

If the selected Julia environment does not already have the **IJulia** package installed, Spine Toolbox asks for
permission to install it. The wizard then creates the Jupyter kernel specification and displays the installation
progress.

.. image:: img/execution_methods/julia_kernel_manager_page2.png
   :align: center
   :width: 55%

Wait until the installation completes successfully.

.. image:: img/execution_methods/julia_kernel_manager_page_success.png
   :align: center
   :width: 55%

Close the wizard and return to the **Tools** page in :menuselection:`File --> Settings...`. The newly created kernel
will be available in the **Julia Jupyter Kernel** field and can be selected as the default kernel for Julia Tools
that use the **Jupyter kernel** execution method.

If a required kernel is not available, or if you need to recreate a kernel specification, you can use the
**Julia Kernel Manager** again.

Advanced users who prefer to install or manage kernel specifications manually should refer to the official Jupyter
and **IJulia** documentation.

.. important::

   If your Tool depends on Julia packages that are not part of the standard library, those packages must be installed
   in the Julia environment associated with the selected Jupyter kernel.

.. note::

   Jupyter kernels make it possible to execute Julia Tools using a different Julia executable or Julia project than
   the default configuration in Spine Toolbox.

.. note::

   The kernel specification created by Spine Toolbox is associated with the selected Julia executable and Julia
   project. If either changes, a new kernel specification may need to be created.

.. _conda-environments:

Conda Environments
******************

Spine Toolbox can use Jupyter kernels created outside the application, including kernels associated with Conda
environments.

To enable Conda integration, specify the Conda executable in the **Conda executable** field on the **Tools** page
in :menuselection:`File --> Settings...`. After a valid Conda executable has been selected, Spine Toolbox
automatically reloads the available Jupyter kernels. Kernels associated with Conda environments then become available
in the kernel selection fields throughout the application.

In general, if Jupyter can see the kernel, Spine Toolbox can see the kernel. Kernels registered manually appear in the
same kernel selection fields as kernels created using the Python Kernel Manager or Julia Kernel Manager.

For example, to create a Python kernel for a Conda environment, first create and activate the environment::

   conda create -n test python=3.11
   conda activate test

Install **ipykernel**::

   pip install ipykernel

Register the environment as a Jupyter kernel::

   python -m ipykernel install --user --name test --display-name "Python (test)"

The newly registered kernel should become available in Spine Toolbox in the **Python Jupyter Kernel** field on the
**Tools** page in :menuselection:`File --> Settings...`.

Kernels can also be created manually for Julia environments and other Jupyter-supported languages. Please refer to
the appropriate Jupyter, **ipykernel**, or **IJulia** documentation for details.

.. note::

   If you create new Conda environments or register additional Jupyter kernels while Spine Toolbox is running,
   restarting the application may be necessary before the new kernels become visible.

.. _gams:

GAMS
****

Executing GAMS Tools or working with GDX files requires a GAMS installation.

GAMS can be downloaded from:

https://www.gams.com/download/

.. note::

   A GAMS license is not required for basic testing, as the demo version works as well.

.. important::

   The bitness (32-bit or 64-bit) of GAMS must match the bitness of the Python interpreter used by Spine Toolbox.

The GAMS executable can be configured on the **Tools** page in :menuselection:`File --> Settings...`.

By default, Spine Toolbox attempts to locate GAMS automatically using the system configuration. You can override
the detected installation by selecting a different GAMS executable manually.

Executable
**********

Executable Tools can be used to execute external programs and shell commands as part of a Spine Toolbox workflow.

Like other Tool types, Executable Tools require a **Tool Specification**. The Tool Specification may define a default
program to execute. Alternatively, a command can be specified directly in **Tool Properties** instead of using a
program defined in the Tool Specification.

Execution settings are configured in **Tool Properties** using the **Shell** setting and, when no main program is
defined, the **Command** field.

The available **Shell** options depend on the operating system:

* **Direct execution** executes the specified program directly.
* **Command Prompt** executes the command using the Windows Command Prompt.
* **PowerShell** executes the command using Windows PowerShell.
* **bash** executes the command using the Bash shell on non-Windows platforms.

When **Direct execution** is selected, Spine Toolbox executes the program specified either in the
**Tool Specification** or in the **Tool Properties**.

When no main program is defined, the command specified in **Tool Properties** is executed either directly or through
the selected shell, depending on the **Shell** setting.

The example below shows a minimal Executable Tool configured to execute the ``dir`` command using **Command Prompt**.

First, create a simple Tool Specification using the Tool Specification Editor.

.. image:: img/execution_methods/minimal_executable_tool_spec.png
 :align: center
 :width: 50%

Next, assign the ``executable_tool`` specification to a Tool. Select the Tool in **Design View**, then in
**Tool Properties** select **Command Prompt** as the shell and enter ``dir`` in the **Command** field.

.. image:: img/execution_methods/minimal_executable_tool.png
 :align: center
 :width: 50%

Detached Consoles
*****************

Detached Jupyter Consoles provide an interactive environment that is independent of any Tool or workflow item. They
can be opened from the **Consoles** menu.

The menu is populated dynamically with the Jupyter kernels available on your system. Unlike Tool execution Consoles,
detached Consoles are not associated with any Tool or workflow item.

Detached Consoles are useful for experimenting with code, verifying that a kernel has access to the required
packages, testing scripts, or debugging issues before executing a complete workflow.

.. image:: img/execution_methods/jupyter_consoles_menu.png
   :align: center
   :width: 55%

Officially, Spine Toolbox supports Python and Julia Jupyter kernels. Other Jupyter kernels may also work in detached
Consoles if they are installed on the system. However, their use is not officially supported and has not been
extensively tested.

For more information about Jupyter kernels, see the official Jupyter documentation:

* https://docs.jupyter.org/en/latest/projects/kernels.html
* https://github.com/jupyter/jupyter/wiki/Jupyter-kernels
