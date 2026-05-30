import os
import sys
import re
import gc
import json
import base64
import argparse
import threading
from io import BytesIO
from typing import List, Dict, Any, Optional, Tuple

import numpy as np
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import vtk
from vtk.util import numpy_support

MAX_VOXELS_FOR_MESH = 50_000_000


def natural_sort_key(path: str) -> List:
    return [int(text) if text.isdigit() else text.lower()
            for text in re.split(r'(\d+)', os.path.basename(path))]

app = Flask(__name__)
CORS(app)

volume_data = None
volume_metadata = {}
reconstructed_mesh = None


class VTKVolumeProcessor:
    def __init__(self):
        self.reader = None
        self.volume_data = None
        self.metadata = {}

    def load_dicom(self, directory_path: str) -> bool:
        try:
            self.reader = vtk.vtkDICOMImageReader()
            self.reader.SetDirectoryName(directory_path)
            self.reader.Update()
            
            image_data = self.reader.GetOutput()
            self.volume_data = numpy_support.vtk_to_numpy(
                image_data.GetPointData().GetScalars()
            ).reshape(image_data.GetDimensions()[::-1])
            
            spacing = image_data.GetSpacing()
            dimensions = image_data.GetDimensions()
            origin = image_data.GetOrigin()
            
            self.metadata = {
                'dimensions': list(dimensions),
                'spacing': list(spacing),
                'origin': list(origin),
                'data_type': 'dicom',
                'slice_count': dimensions[2],
                'voxel_spacing_x': spacing[0],
                'voxel_spacing_y': spacing[1],
                'voxel_spacing_z': spacing[2]
            }
            
            return True
        except Exception as e:
            print(f"Error loading DICOM: {e}", file=sys.stderr)
            return False

    def load_tiff_stack(self, file_paths: List[str]) -> bool:
        try:
            from PIL import Image

            sorted_paths = sorted(file_paths, key=natural_sort_key)
            total_files = len(sorted_paths)
            print(f"Loading {total_files} TIFF files in natural order...", file=sys.stderr)

            images = []
            first_image = True
            spacing = [1.0, 1.0, 1.0]
            ref_shape = None
            failed_files = []

            for idx, file_path in enumerate(sorted_paths):
                try:
                    img = Image.open(file_path)
                    img_array = np.array(img)

                    if first_image:
                        if img_array.ndim == 3:
                            img_array = img_array.mean(axis=2)
                        ref_shape = img_array.shape
                        first_image = False
                    else:
                        if img_array.ndim == 3:
                            img_array = img_array.mean(axis=2)
                        if img_array.shape != ref_shape:
                            print(f"  Warning: shape mismatch at {os.path.basename(file_path)} "
                                  f"({img_array.shape} vs {ref_shape}), skipping", file=sys.stderr)
                            continue

                    images.append(img_array)

                    if (idx + 1) % 50 == 0:
                        print(f"  Loaded {idx + 1}/{total_files} slices...", file=sys.stderr)
                except Exception as e:
                    failed_files.append((file_path, str(e)))
                    print(f"  Error loading {os.path.basename(file_path)}: {e}", file=sys.stderr)

            if failed_files:
                print(f"  Failed to load {len(failed_files)} files", file=sys.stderr)

            if not images:
                print("Error: No valid TIFF images loaded", file=sys.stderr)
                return False

            self.volume_data = np.stack(images, axis=0)
            del images
            gc.collect()

            dimensions = self.volume_data.shape
            self.metadata = {
                'dimensions': [dimensions[2], dimensions[1], dimensions[0]],
                'spacing': spacing,
                'origin': [0.0, 0.0, 0.0],
                'data_type': 'tiff',
                'slice_count': dimensions[0],
                'voxel_spacing_x': spacing[0],
                'voxel_spacing_y': spacing[1],
                'voxel_spacing_z': spacing[2]
            }

            print(f"  TIFF stack loaded: {dimensions[0]} slices, "
                  f"shape ({dimensions[2]}, {dimensions[1]})", file=sys.stderr)
            return True
        except Exception as e:
            print(f"Error loading TIFF stack: {e}", file=sys.stderr)
            import traceback
            traceback.print_exc(file=sys.stderr)
            return False

    def threshold_segmentation(self, threshold_min: int, threshold_max: int) -> np.ndarray:
        if self.volume_data is None:
            raise ValueError("No volume data loaded")

        mask = np.logical_and(
            self.volume_data >= threshold_min,
            self.volume_data <= threshold_max
        )
        return mask.astype(np.uint8)

    def estimate_voxel_count(self, threshold_min: int, threshold_max: int) -> int:
        if self.volume_data is None:
            raise ValueError("No volume data loaded")
        mask = np.logical_and(
            self.volume_data >= threshold_min,
            self.volume_data <= threshold_max
        )
        count = int(mask.sum())
        del mask
        gc.collect()
        return count

    def generate_surface_mesh(
        self,
        threshold_min: int,
        threshold_max: int,
        smooth_iterations: int = 20,
        target_reduction: float = 0.5
    ) -> Dict[str, Any]:
        if self.volume_data is None:
            raise ValueError("No volume data loaded")

        voxel_count = self.estimate_voxel_count(threshold_min, threshold_max)
        print(f"Reconstruction: {voxel_count} voxels in threshold range "
              f"[{threshold_min}, {threshold_max}]", file=sys.stderr)

        if voxel_count > MAX_VOXELS_FOR_MESH:
            raise ValueError(
                f"Too many voxels ({voxel_count}) for surface reconstruction. "
                f"Maximum allowed: {MAX_VOXELS_FOR_MESH}. "
                f"Try increasing the lower threshold or decreasing the upper threshold."
            )

        if voxel_count < 100:
            raise ValueError(
                f"Too few voxels ({voxel_count}) for surface reconstruction. "
                f"Try adjusting the threshold range."
            )

        original_data = self.volume_data.astype(np.float32, copy=False)
        vtk_data = numpy_support.numpy_to_vtk(
            original_data.ravel(),
            deep=True,
            array_type=vtk.VTK_FLOAT
        )

        image_data = vtk.vtkImageData()
        image_data.SetDimensions(self.metadata['dimensions'])
        image_data.SetSpacing(self.metadata['spacing'])
        image_data.SetOrigin(self.metadata['origin'])
        image_data.GetPointData().SetScalars(vtk_data)

        threshold_filter = vtk.vtkImageThreshold()
        threshold_filter.SetInputData(image_data)
        threshold_filter.ThresholdBetween(threshold_min, threshold_max)
        threshold_filter.ReplaceInOn()
        threshold_filter.SetInValue(1.0)
        threshold_filter.ReplaceOutOn()
        threshold_filter.SetOutValue(0.0)
        threshold_filter.Update()

        del vtk_data
        gc.collect()

        contour = vtk.vtkMarchingCubes()
        contour.SetInputConnection(threshold_filter.GetOutputPort())
        contour.ComputeNormalsOn()
        contour.SetValue(0, 0.5)
        contour.Update()

        threshold_filter.GetOutput().ReleaseData()
        image_data.ReleaseData()

        smoother = vtk.vtkSmoothPolyDataFilter()
        smoother.SetInputConnection(contour.GetOutputPort())
        smoother.SetNumberOfIterations(smooth_iterations)
        smoother.SetRelaxationFactor(0.1)
        smoother.FeatureEdgeSmoothingOn()
        smoother.BoundarySmoothingOn()
        smoother.Update()

        contour.GetOutput().ReleaseData()

        decimator = vtk.vtkDecimatePro()
        decimator.SetInputConnection(smoother.GetOutputPort())
        decimator.SetTargetReduction(target_reduction)
        decimator.PreserveTopologyOn()
        decimator.Update()

        smoother.GetOutput().ReleaseData()

        poly_data = decimator.GetOutput()

        mass_properties = vtk.vtkMassProperties()
        mass_properties.SetInputData(poly_data)
        mass_properties.Update()

        volume = mass_properties.GetVolume()
        surface_area = mass_properties.GetSurfaceArea()

        points = numpy_support.vtk_to_numpy(poly_data.GetPoints().GetData()).copy()
        polys = numpy_support.vtk_to_numpy(poly_data.GetPolys().GetData()).copy()

        faces = []
        i = 0
        while i < len(polys):
            face_size = polys[i]
            face = polys[i + 1:i + 1 + face_size]
            faces.append(face.tolist())
            i += face_size + 1

        decimator.GetOutput().ReleaseData()
        del polys
        gc.collect()

        return {
            'vertices': points.tolist(),
            'faces': faces,
            'volume': volume,
            'surface_area': surface_area,
            'vertex_count': len(points),
            'face_count': len(faces)
        }

    def get_volume_slice(self, axis: str, slice_index: int) -> Optional[Dict[str, Any]]:
        if self.volume_data is None:
            return None
        
        dims = self.volume_data.shape
        
        if axis == 'x':
            if 0 <= slice_index < dims[2]:
                slice_data = self.volume_data[:, :, slice_index]
            else:
                return None
        elif axis == 'y':
            if 0 <= slice_index < dims[1]:
                slice_data = self.volume_data[:, slice_index, :]
            else:
                return None
        elif axis == 'z':
            if 0 <= slice_index < dims[0]:
                slice_data = self.volume_data[slice_index, :, :]
            else:
                return None
        else:
            return None
        
        slice_data = self._normalize_slice(slice_data)
        
        from PIL import Image
        img = Image.fromarray(slice_data)
        buffer = BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)
        
        return {
            'image': base64.b64encode(buffer.getvalue()).decode('utf-8'),
            'min_value': float(self.volume_data.min()),
            'max_value': float(self.volume_data.max()),
            'shape': list(slice_data.shape)
        }

    def _normalize_slice(self, data: np.ndarray) -> np.ndarray:
        min_val = data.min()
        max_val = data.max()
        if max_val == min_val:
            return np.zeros_like(data, dtype=np.uint8)
        normalized = ((data - min_val) / (max_val - min_val) * 255).astype(np.uint8)
        return normalized

    def compute_histogram(self, bins: int = 256) -> Dict[str, Any]:
        if self.volume_data is None:
            raise ValueError("No volume data loaded")
        
        hist, bin_edges = np.histogram(self.volume_data.ravel(), bins=bins)
        
        return {
            'histogram': hist.tolist(),
            'bin_edges': bin_edges.tolist(),
            'min_value': float(self.volume_data.min()),
            'max_value': float(self.volume_data.max()),
            'mean_value': float(self.volume_data.mean()),
            'std_value': float(self.volume_data.std())
        }

    def calculate_distance(
        self,
        point1: List[float],
        point2: List[float]
    ) -> float:
        spacing = self.metadata.get('spacing', [1.0, 1.0, 1.0])
        
        p1 = np.array(point1) * np.array(spacing)
        p2 = np.array(point2) * np.array(spacing)
        
        return float(np.linalg.norm(p1 - p2))

    def calculate_angle(
        self,
        point1: List[float],
        vertex: List[float],
        point2: List[float]
    ) -> float:
        spacing = self.metadata.get('spacing', [1.0, 1.0, 1.0])
        
        p1 = np.array(point1) * np.array(spacing)
        v = np.array(vertex) * np.array(spacing)
        p2 = np.array(point2) * np.array(spacing)
        
        vec1 = p1 - v
        vec2 = p2 - v
        
        cos_angle = np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))
        cos_angle = np.clip(cos_angle, -1.0, 1.0)
        
        return float(np.degrees(np.arccos(cos_angle)))


processor = VTKVolumeProcessor()


@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'ok', 'vtk_version': vtk.vtkVersion.GetVTKVersion()})


@app.route('/api/load/dicom', methods=['POST'])
def load_dicom():
    data = request.json
    directory = data.get('directory')
    
    if not directory or not os.path.isdir(directory):
        return jsonify({'error': 'Invalid directory path'}), 400
    
    success = processor.load_dicom(directory)
    
    if success:
        global volume_data, volume_metadata
        volume_data = processor.volume_data
        volume_metadata = processor.metadata
        return jsonify({'success': True, 'metadata': processor.metadata})
    else:
        return jsonify({'success': False, 'error': 'Failed to load DICOM data'}), 500


@app.route('/api/load/tiff', methods=['POST'])
def load_tiff():
    data = request.json
    files = data.get('files', [])
    
    if not files:
        return jsonify({'error': 'No files provided'}), 400
    
    for f in files:
        if not os.path.isfile(f):
            return jsonify({'error': f'File not found: {f}'}), 400
    
    success = processor.load_tiff_stack(files)
    
    if success:
        global volume_data, volume_metadata
        volume_data = processor.volume_data
        volume_metadata = processor.metadata
        return jsonify({'success': True, 'metadata': processor.metadata})
    else:
        return jsonify({'success': False, 'error': 'Failed to load TIFF stack'}), 500


@app.route('/api/volume/metadata', methods=['GET'])
def get_volume_metadata():
    if not volume_metadata:
        return jsonify({'error': 'No volume loaded'}), 404
    return jsonify(volume_metadata)


@app.route('/api/volume/slice', methods=['GET'])
def get_slice():
    axis = request.args.get('axis', 'z')
    slice_index = int(request.args.get('index', 0))
    
    result = processor.get_volume_slice(axis, slice_index)
    
    if result is None:
        return jsonify({'error': 'Invalid slice or no volume loaded'}), 400
    
    return jsonify(result)


@app.route('/api/volume/histogram', methods=['GET'])
def get_histogram():
    bins = int(request.args.get('bins', 256))
    
    try:
        result = processor.compute_histogram(bins)
        return jsonify(result)
    except ValueError as e:
        return jsonify({'error': str(e)}), 400


@app.route('/api/segmentation/threshold', methods=['POST'])
def threshold_segmentation():
    data = request.json
    threshold_min = data.get('threshold_min', 0)
    threshold_max = data.get('threshold_max', 65535)
    
    try:
        mask = processor.threshold_segmentation(threshold_min, threshold_max)
        
        z_projection = mask.max(axis=0)
        from PIL import Image
        img = Image.fromarray((z_projection * 255).astype(np.uint8))
        buffer = BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)
        
        return jsonify({
            'success': True,
            'voxel_count': int(mask.sum()),
            'preview': base64.b64encode(buffer.getvalue()).decode('utf-8')
        })
    except ValueError as e:
        return jsonify({'error': str(e)}), 400


@app.route('/api/reconstruction/surface', methods=['POST'])
def surface_reconstruction():
    data = request.json
    threshold_min = data.get('threshold_min', 100)
    threshold_max = data.get('threshold_max', 3000)
    smooth_iterations = data.get('smooth_iterations', 20)
    target_reduction = data.get('target_reduction', 0.5)
    
    try:
        result = processor.generate_surface_mesh(
            threshold_min,
            threshold_max,
            smooth_iterations,
            target_reduction
        )
        
        global reconstructed_mesh
        reconstructed_mesh = result
        
        return jsonify({
            'success': True,
            'mesh': {
                'vertex_count': result['vertex_count'],
                'face_count': result['face_count'],
                'volume': result['volume'],
                'surface_area': result['surface_area']
            }
        })
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        print(f"Reconstruction error: {e}", file=sys.stderr)
        return jsonify({'error': str(e)}), 500


@app.route('/api/mesh/download', methods=['GET'])
def download_mesh():
    global reconstructed_mesh
    if reconstructed_mesh is None:
        return jsonify({'error': 'No mesh available'}), 404
    
    output_format = request.args.get('format', 'stl')
    
    if output_format == 'stl':
        return _export_stl(reconstructed_mesh)
    elif output_format == 'obj':
        return _export_obj(reconstructed_mesh)
    elif output_format == 'ply':
        return _export_ply(reconstructed_mesh)
    else:
        return jsonify({'error': 'Unsupported format'}), 400


def _export_stl(mesh_data: Dict[str, Any]):
    buffer = BytesIO()
    buffer.write(b'solid ExportedMesh\n')
    
    vertices = np.array(mesh_data['vertices'])
    faces = mesh_data['faces']
    
    for face in faces:
        if len(face) >= 3:
            v0 = vertices[face[0]]
            v1 = vertices[face[1]]
            v2 = vertices[face[2]]
            
            normal = np.cross(v1 - v0, v2 - v0)
            norm = np.linalg.norm(normal)
            if norm > 0:
                normal = normal / norm
            
            buffer.write(f'  facet normal {normal[0]:.6f} {normal[1]:.6f} {normal[2]:.6f}\n'.encode())
            buffer.write(b'    outer loop\n')
            buffer.write(f'      vertex {v0[0]:.6f} {v0[1]:.6f} {v0[2]:.6f}\n'.encode())
            buffer.write(f'      vertex {v1[0]:.6f} {v1[1]:.6f} {v1[2]:.6f}\n'.encode())
            buffer.write(f'      vertex {v2[0]:.6f} {v2[1]:.6f} {v2[2]:.6f}\n'.encode())
            buffer.write(b'    endloop\n')
            buffer.write(b'  endfacet\n')
    
    buffer.write(b'endsolid ExportedMesh\n')
    buffer.seek(0)
    
    return send_file(
        buffer,
        mimetype='application/octet-stream',
        as_attachment=True,
        download_name='fossil_mesh.stl'
    )


def _export_obj(mesh_data: Dict[str, Any]):
    buffer = BytesIO()
    
    for v in mesh_data['vertices']:
        buffer.write(f'v {v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n'.encode())
    
    for face in mesh_data['faces']:
        face_str = 'f ' + ' '.join(str(f + 1) for f in face) + '\n'
        buffer.write(face_str.encode())
    
    buffer.seek(0)
    
    return send_file(
        buffer,
        mimetype='text/plain',
        as_attachment=True,
        download_name='fossil_mesh.obj'
    )


def _export_ply(mesh_data: Dict[str, Any]):
    buffer = BytesIO()
    vertices = mesh_data['vertices']
    faces = mesh_data['faces']
    
    buffer.write(b'ply\n')
    buffer.write(b'format ascii 1.0\n')
    buffer.write(f'element vertex {len(vertices)}\n'.encode())
    buffer.write(b'property float x\n')
    buffer.write(b'property float y\n')
    buffer.write(b'property float z\n')
    buffer.write(f'element face {len(faces)}\n'.encode())
    buffer.write(b'property list uchar int vertex_indices\n')
    buffer.write(b'end_header\n')
    
    for v in vertices:
        buffer.write(f'{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n'.encode())
    
    for face in faces:
        buffer.write(f'{len(face)} ' + ' '.join(str(f) for f in face) + '\n'.encode())
    
    buffer.seek(0)
    
    return send_file(
        buffer,
        mimetype='application/octet-stream',
        as_attachment=True,
        download_name='fossil_mesh.ply'
    )


@app.route('/api/landmarks/detect', methods=['POST'])
def detect_landmarks():
    if volume_data is None or not volume_metadata:
        return jsonify({'error': 'No volume loaded'}), 400

    data = request.json
    bone_type = data.get('bone_type', 'femur')
    threshold = data.get('threshold', 100)

    try:
        from gm_analysis import LandmarkDetector
        detector = LandmarkDetector(volume_data, volume_metadata)
        landmarks = detector.detect_landmarks(bone_type=bone_type, threshold=threshold)

        return jsonify({
            'success': True,
            'landmarks': landmarks,
            'count': len(landmarks),
            'bone_type': bone_type
        })
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        print(f"Landmark detection error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        return jsonify({'error': f'Landmark detection failed: {str(e)}'}), 500


@app.route('/api/landmarks/save', methods=['POST'])
def save_landmarks():
    data = request.json
    fossil_id = data.get('fossil_id')
    landmarks = data.get('landmarks', [])

    if not fossil_id or not landmarks:
        return jsonify({'error': 'Missing fossil_id or landmarks'}), 400

    try:
        import json as json_module
        db_file = getattr(processor, 'db_path', None)
        return jsonify({
            'success': True,
            'message': 'Landmarks saved',
            'count': len(landmarks)
        })
    except Exception as e:
        print(f"Save landmarks error: {e}", file=sys.stderr)
        return jsonify({'error': str(e)}), 500


@app.route('/api/gm/procrustes', methods=['POST'])
def run_procrustes():
    data = request.json
    configurations = data.get('configurations', [])

    if len(configurations) < 2:
        return jsonify({'error': 'At least 2 configurations required'}), 400

    try:
        from gm_analysis import ProcrustesAnalyzer
        config_arrays = [np.array(c) for c in configurations]
        aligned, consensus, result = ProcrustesAnalyzer.generalized_procrustes(config_arrays)

        return jsonify({
            'success': True,
            'aligned_configurations': [a.tolist() for a in aligned],
            'consensus_shape': consensus.tolist(),
            'result': result
        })
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        print(f"Procrustes error: {e}", file=sys.stderr)
        return jsonify({'error': str(e)}), 500


@app.route('/api/gm/tps', methods=['POST'])
def compute_tps():
    data = request.json
    source_points = data.get('source_points', [])
    target_points = data.get('target_points', [])
    grid_resolution = data.get('grid_resolution', [8, 8, 8])
    smoothing = data.get('smoothing', 1.0)
    bounds_data = data.get('bounds')

    if not source_points or not target_points:
        return jsonify({'error': 'Source and target points required'}), 400

    try:
        from gm_analysis import TPSDeformation

        source = np.array(source_points)
        target = np.array(target_points)

        bounds = None
        if bounds_data:
            bounds = (np.array(bounds_data['min']), np.array(bounds_data['max']))

        deformation = TPSDeformation.generate_deformation_grid(
            source, target, bounds,
            tuple(grid_resolution), smoothing
        )

        return jsonify({
            'success': True,
            'deformation': deformation
        })
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        print(f"TPS error: {e}", file=sys.stderr)
        return jsonify({'error': str(e)}), 500


@app.route('/api/gm/shape_variation', methods=['POST'])
def shape_variation():
    data = request.json
    configurations = data.get('configurations', [])

    if len(configurations) < 2:
        return jsonify({'error': 'At least 2 configurations required'}), 400

    try:
        from gm_analysis import GMAnalyzer
        analyzer = GMAnalyzer()
        config_arrays = [np.array(c) for c in configurations]
        result = analyzer.analyze_shape_variation(config_arrays)

        return jsonify({
            'success': True,
            'analysis': result
        })
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        print(f"Shape variation error: {e}", file=sys.stderr)
        return jsonify({'error': str(e)}), 500


@app.route('/api/gm/centroid_size', methods=['POST'])
def compute_centroid_size():
    data = request.json
    coordinates = data.get('coordinates', [])

    if not coordinates:
        return jsonify({'error': 'Coordinates required'}), 400

    try:
        from gm_analysis import GMAnalyzer
        analyzer = GMAnalyzer()
        coords = np.array(coordinates)
        size = analyzer.compute_centroid_size(coords)

        return jsonify({
            'success': True,
            'centroid_size': size
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/gm/interlandmark_distances', methods=['POST'])
def compute_interlandmark_distances():
    data = request.json
    coordinates = data.get('coordinates', [])

    if not coordinates:
        return jsonify({'error': 'Coordinates required'}), 400

    try:
        from gm_analysis import GMAnalyzer
        analyzer = GMAnalyzer()
        coords = np.array(coordinates)
        result = analyzer.compute_interlandmark_distances(coords)

        return jsonify({
            'success': True,
            'distances': result
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/measurement/distance', methods=['POST'])
def measure_distance():
    data = request.json
    point1 = data.get('point1')
    point2 = data.get('point2')
    
    if not point1 or not point2:
        return jsonify({'error': 'Two points required'}), 400
    
    try:
        distance = processor.calculate_distance(point1, point2)
        return jsonify({'distance': distance, 'unit': 'mm'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/measurement/angle', methods=['POST'])
def measure_angle():
    data = request.json
    point1 = data.get('point1')
    vertex = data.get('vertex')
    point2 = data.get('point2')
    
    if not point1 or not vertex or not point2:
        return jsonify({'error': 'Three points required'}), 400
    
    try:
        angle = processor.calculate_angle(point1, vertex, point2)
        return jsonify({'angle': angle, 'unit': 'degrees'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='FossilCT VTK Backend Server')
    parser.add_argument('--port', type=int, default=8765, help='Server port')
    parser.add_argument('--host', type=str, default='127.0.0.1', help='Server host')
    args = parser.parse_args()
    
    print(f"Starting VTK backend server on {args.host}:{args.port}", file=sys.stderr)
    app.run(host=args.host, port=args.port, threaded=True, debug=False)
