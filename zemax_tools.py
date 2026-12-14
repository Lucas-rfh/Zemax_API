import clr, os, winreg
import numpy as np
import matplotlib.pyplot as plt
from itertools import islice
import pandas as pd

class PythonStandaloneApplication(object):
    class LicenseException(Exception):
        pass
    class ConnectionException(Exception):
        pass
    class InitializationException(Exception):
        pass
    class SystemNotPresentException(Exception):
        pass

    def __init__(self, path=None):
        # determine location of ZOSAPI_NetHelper.dll & add as reference
        aKey = winreg.OpenKey(winreg.ConnectRegistry(None, winreg.HKEY_CURRENT_USER), r"Software\Zemax", 0, winreg.KEY_READ)
        zemaxData = winreg.QueryValueEx(aKey, 'ZemaxRoot')
        NetHelper = os.path.join(os.sep, zemaxData[0], r'ZOS-API\Libraries\ZOSAPI_NetHelper.dll')
        winreg.CloseKey(aKey)
        clr.AddReference(NetHelper)
        import ZOSAPI_NetHelper
        
        # Find the installed version of OpticStudio
        #if len(path) == 0:
        if path is None:
            isInitialized = ZOSAPI_NetHelper.ZOSAPI_Initializer.Initialize()
        else:
            # Note -- uncomment the following line to use a custom initialization path
            isInitialized = ZOSAPI_NetHelper.ZOSAPI_Initializer.Initialize(path)
        
        # determine the ZOS root directory
        if isInitialized:
            dir = ZOSAPI_NetHelper.ZOSAPI_Initializer.GetZemaxDirectory()
        else:
            raise PythonStandaloneApplication.InitializationException("Unable to locate Zemax OpticStudio.  Try using a hard-coded path.")

        # add ZOS-API referencecs
        clr.AddReference(os.path.join(os.sep, dir, "ZOSAPI.dll"))
        clr.AddReference(os.path.join(os.sep, dir, "ZOSAPI_Interfaces.dll"))
        import ZOSAPI

        # create a reference to the API namespace
        self.ZOSAPI = ZOSAPI

        # create a reference to the API namespace
        self.ZOSAPI = ZOSAPI

        # Create the initial connection class
        self.TheConnection = ZOSAPI.ZOSAPI_Connection()

        if self.TheConnection is None:
            raise PythonStandaloneApplication.ConnectionException("Unable to initialize .NET connection to ZOSAPI")

        self.TheApplication = self.TheConnection.CreateNewApplication()
        if self.TheApplication is None:
            raise PythonStandaloneApplication.InitializationException("Unable to acquire ZOSAPI application")

        if self.TheApplication.IsValidLicenseForAPI == False:
            raise PythonStandaloneApplication.LicenseException("License is not valid for ZOSAPI use")

        self.TheSystem = self.TheApplication.PrimarySystem
        if self.TheSystem is None:
            raise PythonStandaloneApplication.SystemNotPresentException("Unable to acquire Primary system")

    def __del__(self):
        if self.TheApplication is not None:
            self.TheApplication.CloseApplication()
            self.TheApplication = None
        
        self.TheConnection = None
    
    def OpenFile(self, filepath, saveIfNeeded):
        if self.TheSystem is None:
            raise PythonStandaloneApplication.SystemNotPresentException("Unable to acquire Primary system")
        self.TheSystem.LoadFile(filepath, saveIfNeeded)

    def CloseFile(self, save):
        if self.TheSystem is None:
            raise PythonStandaloneApplication.SystemNotPresentException("Unable to acquire Primary system")
        self.TheSystem.Close(save)

    def SamplesDir(self):
        if self.TheApplication is None:
            raise PythonStandaloneApplication.InitializationException("Unable to acquire ZOSAPI application")

        return self.TheApplication.SamplesDir

    def ExampleConstants(self):
        if self.TheApplication.LicenseStatus == self.ZOSAPI.LicenseStatusType.PremiumEdition:
            return "Premium"
        elif self.TheApplication.LicenseStatus == self.ZOSAPI.LicenseStatusType.EnterpriseEdition:
            return "Enterprise"
        elif self.TheApplication.LicenseStatus == self.ZOSAPI.LicenseStatusType.ProfessionalEdition:
            return "Professional"
        elif self.TheApplication.LicenseStatus == self.ZOSAPI.LicenseStatusType.StandardEdition:
            return "Standard"
        elif self.TheApplication.LicenseStatus == self.ZOSAPI.LicenseStatusType.OpticStudioHPCEdition:
            return "HPC"
        else:
            return "Invalid"
    
    def reshape(self, data, x, y, transpose = False):
        """Converts a System.Double[,] to a 2D list for plotting or post processing
        
        Parameters
        ----------
        data      : System.Double[,] data directly from ZOS-API 
        x         : x width of new 2D list [use var.GetLength(0) for dimension]
        y         : y width of new 2D list [use var.GetLength(1) for dimension]
        transpose : transposes data; needed for some multi-dimensional line series data
        
        Returns
        -------
        res       : 2D list; can be directly used with Matplotlib or converted to
                    a numpy array using numpy.asarray(res)
        """
        if type(data) is not list:
            data = list(data)
        var_lst = [y] * x;
        it = iter(data)
        res = [list(islice(it, i)) for i in var_lst]
        if transpose:
            return self.transpose(res);
        return res
    
    def transpose(self, data):
        """Transposes a 2D list (Python3.x or greater).  
        
        Useful for converting mutli-dimensional line series (i.e. FFT PSF)
        
        Parameters
        ----------
        data      : Python native list (if using System.Data[,] object reshape first)    
        
        Returns
        -------
        res       : transposed 2D list
        """
        if type(data) is not list:
            data = list(data)
        return list(map(list, zip(*data)))

#---------------------------------------------------------------------------
# LIST OF FUNCTIONS
#---------------------------------------------------------------------------
def create_surfaces(TheLDE, n):
    """
    Make the LDE contain exactly n surfaces between OBJ (0) and IMA (n+1).
    Afterwards, surfaces 1..n exist and can be edited with GetSurfaceAt(i).
    Safe to call on a fresh system or repeatedly.
    """
    n_current = TheLDE.NumberOfSurfaces - 2        # exclude OBJ and IMA

    while n_current < n:                            # add before the image surface
        TheLDE.InsertNewSurfaceAt(TheLDE.NumberOfSurfaces - 1)
        n_current += 1

    while n_current > n:                            # remove surfaces next to the image
        TheLDE.RemoveSurfaceAt(TheLDE.NumberOfSurfaces - 2)
        n_current -= 1

    return n





def set_surface_aperture(zos, position, radius, shape="circular", min_radius=0.0,
                         x_decenter=0.0, y_decenter=0.0):
    """
    Set the clear aperture of a surface (e.g. the Grid Phase surface).

    Parameters
    ----------
    surf_idx : int
        LDE surface number.
    radius : float
        Circular: maximum radius. Rectangular: half-width in x and y (mm).
    shape : "circular", "rectangular" or "none"
    min_radius : float
        Inner radius for an obscuration (circular only).
    """
    ZOS = zos.ZOSAPI
    Types = ZOS.Editors.LDE.SurfaceApertureTypes
    surf = zos.TheSystem.LDE.GetSurfaceAt(position)

    if shape == "circular":
        ap = surf.ApertureData.CreateApertureTypeSettings(Types.CircularAperture)
        s = ap._S_CircularAperture
        s.MinimumRadius = min_radius
        s.MaximumRadius = radius
    elif shape == "rectangular":
        ap = surf.ApertureData.CreateApertureTypeSettings(Types.RectangularAperture)
        s = ap._S_RectangularAperture
        s.XHalfWidth = radius
        s.YHalfWidth = radius
    else:
        raise ValueError("shape must be 'circular', 'rectangular' or 'none'")

    s.XDecenter = x_decenter
    s.YDecenter = y_decenter
    surf.ApertureData.ChangeApertureTypeSettings(ap)
    surf.SemiDiameter = radius





def system_params(zos, wavelength_um, aperture_diameter, stop_surface=None, clear_aperture=True):
    """
    Configure the basic system parameters.

    Parameters
    ----------
    zos : PythonStandaloneApplication
    wavelength_um : float
        Wavelength in micrometres (OpticStudio's native unit), e.g. 0.852.
    aperture_diameter : float
        Entrance pupil diameter in lens units (mm).
    stop_surface : int or None
        If given, this surface becomes the stop, and its semi-diameter is set
        to aperture_diameter / 2.
    clear_aperture : bool
        If True (and stop_surface is given), also put a circular clear aperture
        of the same size on the stop surface.
    """
    ZOS = zos.ZOSAPI
    TheSystem = zos.TheSystem
    TheLDE = TheSystem.LDE

    # Units: mm
    TheSystem.SystemData.Units.LensUnits = ZOS.SystemData.ZemaxSystemUnits.Millimeters

    # Wavelength: one wavelength only, set as primary
    wls = TheSystem.SystemData.Wavelengths
    while wls.NumberOfWavelengths > 1:
        wls.RemoveWavelength(wls.NumberOfWavelengths)
    wl = wls.GetWavelength(1)
    wl.Wavelength = wavelength_um
    wl.Weight = 1.0
    wl.MakePrimary()

    # System aperture: entrance pupil diameter
    sa = TheSystem.SystemData.Aperture
    sa.ApertureType = ZOS.SystemData.ZemaxApertureType.EntrancePupilDiameter
    sa.ApertureValue = aperture_diameter

    # Stop surface and optional clear aperture
    if stop_surface is not None:
        surf = TheLDE.GetSurfaceAt(stop_surface)
        surf.IsStop = True
        surf.SemiDiameter = aperture_diameter / 2

        if clear_aperture:
            ap = surf.ApertureData.CreateApertureTypeSettings(
                ZOS.Editors.LDE.SurfaceApertureTypes.CircularAperture)
            ap._S_CircularAperture.MaximumRadius = aperture_diameter / 2
            surf.ApertureData.ChangeApertureTypeSettings(ap)
    print(f"System set: λ = {wavelength_um} µm, EPD = {aperture_diameter} mm")  

def object_distance(TheLDE, distance, colimated = True):
    """
    Set the object distance (OBJ surface thickness) to a given value.

    Parameters
    ----------
    TheLDE : ZOSAPI.Editors.LDE
        The LDE object.
    distance : float
        Object distance in lens units (mm).
    """
    if colimated:
        surf_obj = TheLDE.GetSurfaceAt(0)
        surf_obj.Thickness = float('inf')
    surf = TheLDE.GetSurfaceAt(1)
    surf.Thickness = distance
   





def generate_metalens_phase_grid(zos, position, wavelength_um, f_mm, D, N, overwrite=False):
    """
    Create (or reuse) a hyperbolic metalens phase grid .DAT file and configure the
    existing surface `position` as a Grid Phase surface using it.
    Call create_surfaces() first. Returns the .dat file path.

    D : full lens diameter (mm)
    """
    # --- 1. Locate Grid Files folder and build a filename from all parameters ---
    try:
        aKey = winreg.OpenKey(winreg.ConnectRegistry(None, winreg.HKEY_CURRENT_USER),
                              r"Software\Zemax", 0, winreg.KEY_READ)
        zemax_data = winreg.QueryValueEx(aKey, 'ZemaxRoot')[0]
        winreg.CloseKey(aKey)
    except WindowsError:
        raise Exception("Could not find Zemax root directory in the Windows Registry.")
    grid_dir = os.path.join(zemax_data, 'Objects', 'Grid Files')

    tag = lambda x: f"{x:.6g}".replace('.', 'p').replace('-', 'm')
    filename = os.path.join(
        grid_dir, f"metalens_hyp_N{N}_f{tag(f_mm)}_D{tag(D)}_wl{tag(wavelength_um)}.dat")

    # --- 2. Generate the file only if needed ---
    if os.path.isfile(filename) and not overwrite:
        print(f"Reusing existing phase grid: {filename}")
    else:
        print("Generating Phase Grid...")
        semi_diameter = D / 2
        wavelength_mm = wavelength_um * 1e-3
        dx = 2 * semi_diameter / (N - 1)

        x = np.linspace(-semi_diameter, semi_diameter, N)
        X, Y = np.meshgrid(x, x)
        phase = 2 * np.pi * (f_mm - np.sqrt(X**2 + Y**2 + f_mm**2)) / wavelength_mm

        tmp = filename + ".tmp"
        with open(tmp, 'w') as fh:
            fh.write(f"{N} {N} {dx:.10g} {dx:.10g} 0 0 0\n")
            data = np.column_stack([phase.ravel(), np.zeros((N * N, 4))])
            np.savetxt(fh, data, fmt=['%.15g'] + ['%d'] * 4)
        os.replace(tmp, filename)
        print(f"Generated Phase Grid DAT file: {filename}")

    # --- 3. Configure the existing surface (always runs) ---
    surf = zos.TheSystem.LDE.GetSurfaceAt(position)
    surf.Comment = "Metalens (Grid Phase)"
    surf.Thickness = 0.0
    settings = surf.GetSurfaceTypeSettings(
        zos.ZOSAPI.Editors.LDE.SurfaceType.GridPhase)
    surf.ChangeType(settings)
    surf.ImportData.ImportDataFile(filename)

    return filename


def planoconv(TheLDE, ref, csv_path, pos1, pos2):
    df = pd.read_csv(csv_path)
    mask = df.iloc[:, 0] == ref
    
    # Check if the string exists in the dataframe to avoid errors
    if not mask.any():
        print(f"Lens '{ref}' not found.")
        return None
        
    # 2. Get the index of the first matching row
    row_index = df[mask].index[0]
    
    # 3. Extract the 4th (index 3) and 5th (index 4) columns for that row
    # We use .loc to find the row by its index label, and .iloc to select columns by position
    extracted_variable = df.loc[row_index].iloc[[4, 5]].tolist()

    # Setup Surface (The Convex Surface)
    TheLDE.InsertNewSurfaceAt(pos1)
    TheLDE.InsertNewSurfaceAt(pos2)

    surf1 = TheLDE.GetSurfaceAt(pos1)
    surf1.Comment = ref
    surf1.Radius = extracted_variable[0]
    surf1.Thickness = extracted_variable[0]
    surf1.Material = "N-BK7"

    surf2 = TheLDE.GetSurfaceAt(3)
    surf2.Comment = "Lens Back (Plano)"
    surf2.Radius = 0.0         # inf
    surf2.Thickness = 20.0

def glass_plate(TheLDE, position, thickness, material="N-BK7", back_gap=0.0,
                comment="Glass Plate"):
    """
    Configure two existing surfaces (pos1, pos1+1) as a plane-parallel plate.

    thickness : glass thickness (mm)
    material  : catalog glass name
    back_gap  : air distance after the plate, to the next surface or image (mm)
    """
    front = TheLDE.GetSurfaceAt(position)
    front.Comment = f"{comment} Front"
    front.Radius = 0.0
    front.Thickness = thickness
    front.Material = material

    back = TheLDE.GetSurfaceAt(position + 1)
    back.Comment = f"{comment} Back"
    back.Radius = 0.0
    back.Thickness = back_gap
    back.Material = ""          # air
