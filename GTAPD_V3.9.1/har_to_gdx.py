#!/usr/bin/env python3
"""
Convert HAR files to GDX format for GAMSPy GTAP model.

This script reads GTAP HAR files and creates corresponding GDX files
that can be loaded by the GAMSPy implementation.

Usage:
    python har_to_gdx.py [--base-name 10x10]
"""

import os
import sys
import argparse
from typing import Dict, List, Tuple, Any
import numpy as np

from harpy import HarFileIO
import gamspy as gp
from gamspy import Container, Set, Parameter, Alias


def read_har_header(hfi, header_name: str):
    """Read a single header from HAR file."""
    try:
        data = HarFileIO.readHeaderArraysFromFile(hfi, ha_names=[header_name], readData=True)
        if isinstance(data, tuple) and len(data) == 2:
            names, arrays = data
            if arrays:
                return arrays[0]
    except Exception as e:
        print(f"    警告: 读取 {header_name} 失败 - {e}")
    return None


def get_string_array(ha) -> List[str]:
    """Extract string array from header array object."""
    if ha is None:
        return []
    arr = ha.array
    if arr.dtype.kind in ['U', 'S', 'O']:
        return [str(x).strip() for x in arr.flatten()]
    return []


def convert_sets(base_name: str, in_dir: str, out_dir: str) -> bool:
    """
    Convert sets HAR to GDX.
    
    Creates: {base_name}Sets.gdx
    """
    har_path = os.path.join(in_dir, f"sets-{base_name}.har")
    gdx_path = os.path.join(out_dir, f"{base_name}Sets.gdx")
    
    print(f"\n{'='*60}")
    print(f"转换集合: {har_path}")
    print(f"{'='*60}")
    
    if not os.path.exists(har_path):
        print(f"✗ 文件不存在: {har_path}")
        return False
    
    try:
        hfi = HarFileIO.readHarFileInfo(har_path)
        
        # Create GAMSPy container
        m = Container()
        
        # Read and create sets
        # REG - Regions
        ha = read_har_header(hfi, 'REG')
        if ha:
            records = get_string_array(ha)
            reg = Set(m, "reg", records=records, description="Regions")
            print(f"  ✓ reg: {records}")
        
        # COMM - Commodities
        ha = read_har_header(hfi, 'COMM')
        if ha:
            records = get_string_array(ha)
            comm = Set(m, "comm", records=records, description="Commodities")
            print(f"  ✓ comm: {records}")
        
        # ACTS - Activities
        ha = read_har_header(hfi, 'ACTS')
        if ha:
            records = get_string_array(ha)
            acts = Set(m, "acts", records=records, description="Activities")
            print(f"  ✓ acts: {records}")
        
        # ENDW - Endowments
        ha = read_har_header(hfi, 'ENDW')
        if ha:
            records = get_string_array(ha)
            endw = Set(m, "endw", records=records, description="Endowments")
            print(f"  ✓ endw: {records}")
        
        # ENDM - Mobile endowments
        ha = read_har_header(hfi, 'ENDM')
        if ha:
            records = get_string_array(ha)
            endwm = Set(m, "endwm", records=records, description="Mobile endowments")
            print(f"  ✓ endwm: {records}")
        
        # ENDS - Sluggish endowments
        ha = read_har_header(hfi, 'ENDS')
        if ha:
            records = get_string_array(ha)
            endws = Set(m, "endws", records=records, description="Sluggish endowments")
            print(f"  ✓ endws: {records}")
        
        # ENDF - Fixed endowments
        ha = read_har_header(hfi, 'ENDF')
        if ha:
            records = get_string_array(ha)
            endwf = Set(m, "endwf", records=records, description="Fixed endowments")
            print(f"  ✓ endwf: {records}")
        
        # MARG - Margin commodities
        ha = read_har_header(hfi, 'MARG')
        if ha:
            records = get_string_array(ha)
            marg = Set(m, "marg", records=records, description="Margin commodities")
            print(f"  ✓ marg: {records}")
        
        # Write GDX
        m.write(gdx_path)
        print(f"\n✓ 保存到: {gdx_path}")
        return True
        
    except Exception as e:
        print(f"✗ 转换失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def convert_data(base_name: str, in_dir: str, out_dir: str) -> bool:
    """
    Convert base data HAR to GDX.
    
    Creates: {base_name}Dat.gdx
    """
    har_path = os.path.join(in_dir, f"basedata-{base_name}.har")
    gdx_path = os.path.join(out_dir, f"{base_name}Dat.gdx")
    
    print(f"\n{'='*60}")
    print(f"转换数据: {har_path}")
    print(f"{'='*60}")
    
    if not os.path.exists(har_path):
        print(f"✗ 文件不存在: {har_path}")
        return False
    
    try:
        hfi = HarFileIO.readHarFileInfo(har_path)
        header_names = list(hfi.getHeaderArrayNames())
        
        # Create container
        m = Container()
        
        # Define parameters to convert
        param_list = [
            'VDFB', 'VDFP', 'VMFB', 'VMFP',  # Firm purchases
            'VDPB', 'VDPP', 'VMPB', 'VMPP',  # Private purchases
            'VDGB', 'VDGP', 'VMGB', 'VMGP',  # Government purchases
            'VDIB', 'VDIP', 'VMIB', 'VMIP',  # Investment purchases
            'EVFB', 'EVFP', 'EVOS',          # Factor payments
            'VXSB', 'VFOB', 'VCIF', 'VMSB',  # Trade
            'VST', 'VTWR',                   # Margins
            'SAVE', 'VDEP', 'VKB', 'POP',    # Macro
            'MAKS', 'MAKB',                  # Make matrix
        ]
        
        created_sets = {}  # Cache for created sets
        
        for param_name in param_list:
            if param_name not in header_names:
                continue
                
            ha = read_har_header(hfi, param_name)
            if ha is None:
                continue
            
            arr = ha.array
            set_elements = ha.setElements if hasattr(ha, 'setElements') else None
            
            # Create parameter
            gams_name = param_name.lower()
            
            # Build domain sets dynamically
            domain_sets = []
            if set_elements:
                for dim_idx, elements in enumerate(set_elements):
                    set_name = f"s{dim_idx}{gams_name}"  # Must start with letter
                    if set_name not in created_sets:
                        s = Set(m, set_name, records=elements)
                        created_sets[set_name] = s
                    domain_sets.append(created_sets[set_name])
            
            # Convert numpy array to records format with proper domain
            try:
                if arr.ndim == 1:
                    # 1D parameter
                    if set_elements:
                        records = [(set_elements[0][i], float(arr[i])) 
                                  for i in range(len(arr)) if arr[i] != 0]
                    else:
                        records = [(str(i), float(arr[i])) for i in range(len(arr)) if arr[i] != 0]
                    if records:
                        if domain_sets:
                            p = Parameter(m, gams_name, domain=domain_sets, records=records)
                        else:
                            # Create a generic domain set
                            ds = Set(m, f"idx{gams_name}", records=[str(i) for i in range(len(arr))])
                            p = Parameter(m, gams_name, domain=[ds], records=records)
                        print(f"  ✓ {gams_name}: {len(records)} 条记录")
                        
                elif arr.ndim == 2:
                    # 2D parameter
                    records = []
                    for i in range(arr.shape[0]):
                        for j in range(arr.shape[1]):
                            if arr[i, j] != 0:
                                if set_elements:
                                    records.append((set_elements[0][i], set_elements[1][j], float(arr[i, j])))
                                else:
                                    records.append((str(i), str(j), float(arr[i, j])))
                    if records:
                        if domain_sets:
                            p = Parameter(m, gams_name, domain=domain_sets, records=records)
                        else:
                            ds1 = Set(m, f"idx1{gams_name}", records=[str(i) for i in range(arr.shape[0])])
                            ds2 = Set(m, f"idx2{gams_name}", records=[str(i) for i in range(arr.shape[1])])
                            p = Parameter(m, gams_name, domain=[ds1, ds2], records=records)
                        print(f"  ✓ {gams_name}: {len(records)} 条记录 (shape {arr.shape})")
                        
                elif arr.ndim == 3:
                    # 3D parameter
                    records = []
                    for i in range(arr.shape[0]):
                        for j in range(arr.shape[1]):
                            for k in range(arr.shape[2]):
                                if arr[i, j, k] != 0:
                                    if set_elements:
                                        records.append((set_elements[0][i], set_elements[1][j], 
                                                       set_elements[2][k], float(arr[i, j, k])))
                                    else:
                                        records.append((str(i), str(j), str(k), float(arr[i, j, k])))
                    if records:
                        if domain_sets:
                            p = Parameter(m, gams_name, domain=domain_sets, records=records)
                        else:
                            ds1 = Set(m, f"idx1{gams_name}", records=[str(i) for i in range(arr.shape[0])])
                            ds2 = Set(m, f"idx2{gams_name}", records=[str(i) for i in range(arr.shape[1])])
                            ds3 = Set(m, f"idx3{gams_name}", records=[str(i) for i in range(arr.shape[2])])
                            p = Parameter(m, gams_name, domain=[ds1, ds2, ds3], records=records)
                        print(f"  ✓ {gams_name}: {len(records)} 条记录 (shape {arr.shape})")
                        
                elif arr.ndim == 4:
                    # 4D parameter (e.g., VTWR)
                    records = []
                    for i in range(arr.shape[0]):
                        for j in range(arr.shape[1]):
                            for k in range(arr.shape[2]):
                                for l in range(arr.shape[3]):
                                    if arr[i, j, k, l] != 0:
                                        if set_elements:
                                            records.append((set_elements[0][i], set_elements[1][j],
                                                           set_elements[2][k], set_elements[3][l],
                                                           float(arr[i, j, k, l])))
                                        else:
                                            records.append((str(i), str(j), str(k), str(l), float(arr[i, j, k, l])))
                    if records:
                        if domain_sets:
                            p = Parameter(m, gams_name, domain=domain_sets, records=records)
                        else:
                            ds1 = Set(m, f"idx1{gams_name}", records=[str(i) for i in range(arr.shape[0])])
                            ds2 = Set(m, f"idx2{gams_name}", records=[str(i) for i in range(arr.shape[1])])
                            ds3 = Set(m, f"idx3{gams_name}", records=[str(i) for i in range(arr.shape[2])])
                            ds4 = Set(m, f"idx4{gams_name}", records=[str(i) for i in range(arr.shape[3])])
                            p = Parameter(m, gams_name, domain=[ds1, ds2, ds3, ds4], records=records)
                        print(f"  ✓ {gams_name}: {len(records)} 条记录 (shape {arr.shape})")
            except Exception as e:
                print(f"  ✗ {gams_name}: 转换失败 - {e}")
        
        # Write GDX
        m.write(gdx_path)
        print(f"\n✓ 保存到: {gdx_path}")
        return True
        
    except Exception as e:
        print(f"✗ 转换失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def convert_parameters(base_name: str, in_dir: str, out_dir: str) -> bool:
    """
    Convert parameters PRM file to GDX.
    
    Creates: {base_name}Prm.gdx
    """
    prm_path = os.path.join(in_dir, f"default-{base_name}.prm")
    gdx_path = os.path.join(out_dir, f"{base_name}Prm.gdx")
    
    print(f"\n{'='*60}")
    print(f"转换参数: {prm_path}")
    print(f"{'='*60}")
    
    if not os.path.exists(prm_path):
        print(f"✗ 文件不存在: {prm_path}")
        print("  创建默认参数...")
        m = Container()
        m.write(gdx_path)
        print(f"✓ 创建了默认参数文件: {gdx_path}")
        return True
    
    # If PRM file exists, try to read it
    try:
        # PRM files are HAR format
        hfi = HarFileIO.readHarFileInfo(prm_path)
        header_names = list(hfi.getHeaderArrayNames())
        print(f"  找到 {len(header_names)} 个参数头部: {header_names}")
        
        m = Container()
        
        # Parameter name mapping: HAR name -> GAMS name
        param_mapping = {
            'ESBT': 'esubt',    # CES elast. VA/ND
            'ESBC': 'esubc',    # CES elast. intermediate inputs
            'ESBV': 'esubva',   # CES elast. primary factors
            'ESBQ': 'esubq',    # CES elast. commodity sourcing
            'ETRQ': 'etraq',    # CET elast. transformation
            'INCP': 'incpar',   # CDE income parameter
            'SUBP': 'subpar',   # CDE substitution parameter
            'ESBG': 'esubg',    # CES elast. government
            'ESBI': 'esubi',    # CES elast. investment
            'ESBD': 'esubd',    # Armington domestic/import
            'ESBM': 'esubm',    # Armington import sourcing
            'ESBS': 'esubs',    # Transport margin
            'ETRE': 'etrae',    # Factor transformation
            'RFLX': 'rorflex',  # Return flexibility
        }
        
        count = 0
        for har_name, gams_name in param_mapping.items():
            if har_name in header_names:
                try:
                    ha = read_har_header(hfi, har_name)
                    if ha is None or ha.array.size == 0:
                        continue
                    
                    arr = ha.array
                    set_elements = ha.setElements if hasattr(ha, 'setElements') else None
                    
                    # Create domain sets from set elements
                    domain_sets = []
                    if set_elements:
                        for dim_idx, dim_els in enumerate(set_elements):
                            set_name = f"s{dim_idx}{gams_name}"
                            s = Set(m, set_name, records=list(dim_els))
                            domain_sets.append(s)
                    
                    # Convert array to records
                    records = []
                    if arr.ndim == 1:
                        for i in range(len(arr)):
                            if arr[i] != 0:
                                idx = set_elements[0][i] if set_elements else str(i)
                                records.append((idx, float(arr[i])))
                    elif arr.ndim == 2:
                        for i in range(arr.shape[0]):
                            for j in range(arr.shape[1]):
                                if arr[i, j] != 0:
                                    idx0 = set_elements[0][i] if set_elements else str(i)
                                    idx1 = set_elements[1][j] if set_elements else str(j)
                                    records.append((idx0, idx1, float(arr[i, j])))
                    elif arr.ndim == 3:
                        for i in range(arr.shape[0]):
                            for j in range(arr.shape[1]):
                                for k in range(arr.shape[2]):
                                    if arr[i, j, k] != 0:
                                        idx0 = set_elements[0][i] if set_elements else str(i)
                                        idx1 = set_elements[1][j] if set_elements else str(j)
                                        idx2 = set_elements[2][k] if set_elements else str(k)
                                        records.append((idx0, idx1, idx2, float(arr[i, j, k])))
                    
                    if records:
                        if domain_sets:
                            p = Parameter(m, gams_name, domain=domain_sets, records=records)
                        else:
                            p = Parameter(m, gams_name, records=records)
                        print(f"  ✓ {gams_name}: {len(records)} 条记录 (shape {arr.shape})")
                        count += 1
                        
                except Exception as e:
                    print(f"  ✗ {har_name} -> {gams_name}: {e}")
        
        print(f"\n  成功转换 {count} 个参数")
        m.write(gdx_path)
        print(f"✓ 保存到: {gdx_path}")
        return True
        
    except Exception as e:
        print(f"  PRM 文件读取失败: {e}")
        import traceback
        traceback.print_exc()
        print(f"  将创建默认参数...")
        m = Container()
        m.write(gdx_path)
        return True


def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="Convert HAR files to GDX")
    parser.add_argument("--base-name", "-b", default="10x10",
                        help="Base name (10x10 or 9x10)")
    args = parser.parse_args()
    
    print("=" * 60)
    print("HAR → GDX 转换工具")
    print("=" * 60)
    
    in_dir = os.path.dirname(os.path.abspath(__file__))
    out_dir = in_dir
    
    # Convert sets
    success_sets = convert_sets(args.base_name, in_dir, out_dir)
    
    # Convert data
    success_data = convert_data(args.base_name, in_dir, out_dir)
    
    # Convert parameters
    success_prm = convert_parameters(args.base_name, in_dir, out_dir)
    
    print("\n" + "=" * 60)
    print("转换结果:")
    print(f"  集合 (Sets): {'✓' if success_sets else '✗'}")
    print(f"  数据 (Data): {'✓' if success_data else '✗'}")
    print(f"  参数 (Prm):  {'✓' if success_prm else '✗'}")
    print("=" * 60)
    
    return 0 if (success_sets and success_data) else 1


if __name__ == "__main__":
    sys.exit(main())
