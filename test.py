# build_metalens.py
import os
import numpy as np
# Import your custom tools!
from zemax_tools import PythonStandaloneApplication
import zemax_tools as zt


wavelength_um = 0.850
f_mm = 8.5
NA = 0.5
D = f_mm * np.tan(np.arcsin(NA))

if __name__ == '__main__':

  
    print("Connecting to OpticStudio...")
    zos = PythonStandaloneApplication()
    TheSystem = zos.TheSystem
    TheLDE = TheSystem.LDE

    zt.system_params(zos, wavelength_um, aperture_diameter = D, stop_surface=None, clear_aperture=True)
    zt.object_distance(TheLDE, distance = 20, colimated=True)
    # create the surfaces for the entire system (doesn't include the object and image planes)
    zt.create_surfaces(TheLDE, 4)
    

    zt.generate_metalens_phase_grid(zos, position = 2,
                                                   wavelength_um = wavelength_um,
                                                   f_mm=f_mm, D=D, N=2048)



    zt.glass_plate(TheLDE, position =3, thickness=3.5, material="N-BK7", back_gap=10,
                comment="Glass Plate")
    # 4. Save
    save_path = os.path.join(os.path.dirname(__file__), "MyMetalens.zmx")
    TheSystem.SaveAs(save_path)
    print(f"Success! Saved to {save_path}")

    # 5. Clean up
    del zos