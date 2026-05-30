import numpy as np
from scipy import linalg
from scipy.spatial import ConvexHull, KDTree
from scipy.ndimage import label, center_of_mass, distance_transform_edt
from sklearn.cluster import KMeans
from typing import List, Dict, Any, Optional, Tuple

import vtk
from vtk.util import numpy_support


class LandmarkDetector:
    def __init__(self, volume_data: np.ndarray, metadata: dict):
        self.volume = volume_data
        self.metadata = metadata
        self.spacing = np.array(metadata.get('spacing', [1.0, 1.0, 1.0]))
        self.origin = np.array(metadata.get('origin', [0.0, 0.0, 0.0]))

    def extract_bone_region(self, threshold: int = 100) -> np.ndarray:
        mask = self.volume >= threshold
        if mask.sum() == 0:
            raise ValueError("No bone region found at given threshold")
        return mask.astype(np.uint8)

    def detect_landmarks(
        self,
        bone_type: str = 'femur',
        threshold: int = 100
    ) -> List[Dict[str, Any]]:
        mask = self.extract_bone_region(threshold)

        if bone_type == 'femur':
            return self._detect_femur_landmarks(mask)
        elif bone_type == 'humerus':
            return self._detect_humerus_landmarks(mask)
        elif bone_type == 'vertebra':
            return self._detect_vertebra_landmarks(mask)
        else:
            return self._detect_generic_landmarks(mask)

    def _detect_femur_landmarks(self, mask: np.ndarray) -> List[Dict[str, Any]]:
        landmarks = []
        z_slices = mask.max(axis=(1, 2))

        z_indices = np.where(z_slices > 0)[0]
        if len(z_indices) < 10:
            raise ValueError("Insufficient bone data for femur landmark detection")

        z_proximal = z_indices[-1]
        z_distal = z_indices[0]
        z_mid = (z_proximal + z_distal) // 2

        proximal_slice = mask[z_proximal, :, :]
        distal_slice = mask[z_distal, :, :]
        mid_slice = mask[z_mid, :, :]

        femoral_head_center = self._find_blob_center(proximal_slice, z_proximal)
        if femoral_head_center is not None:
            landmarks.append({
                'name': 'femoral_head_center',
                'label': '股骨头中心',
                'position': femoral_head_center.tolist(),
                'position_mm': (femoral_head_center * self.spacing + self.origin).tolist(),
                'type': 'anatomical',
                'confidence': 0.85
            })

        medial_epicenter = self._find_blob_center(distal_slice, z_distal, method='split')
        if medial_epicenter is not None:
            landmarks.append({
                'name': 'medial_epicondyle',
                'label': '内侧髁',
                'position': medial_epicenter.tolist(),
                'position_mm': (medial_epicenter * self.spacing + self.origin).tolist(),
                'type': 'anatomical',
                'confidence': 0.80
            })

        mid_center = self._find_blob_center(mid_slice, z_mid)
        if mid_center is not None:
            landmarks.append({
                'name': 'midshaft_center',
                'label': '骨干中点',
                'position': mid_center.tolist(),
                'position_mm': (mid_center * self.spacing + self.origin).tolist(),
                'type': 'mathematical',
                'confidence': 0.90
            })

        boundary_points = self._extract_boundary_points(mask)
        if len(boundary_points) >= 8:
            sampled = boundary_points[::max(1, len(boundary_points) // 16)]
            for i, pt in enumerate(sampled[:16]):
                landmarks.append({
                    'name': f'surface_{i:03d}',
                    'label': f'表面点 {i+1}',
                    'position': pt.tolist(),
                    'position_mm': (pt * self.spacing + self.origin).tolist(),
                    'type': 'surface',
                    'confidence': 0.70
                })

        return landmarks

    def _detect_humerus_landmarks(self, mask: np.ndarray) -> List[Dict[str, Any]]:
        landmarks = []
        z_slices = mask.max(axis=(1, 2))

        z_indices = np.where(z_slices > 0)[0]
        if len(z_indices) < 10:
            raise ValueError("Insufficient bone data")

        z_proximal = z_indices[-1]
        z_distal = z_indices[0]
        z_mid = (z_proximal + z_distal) // 2

        proximal_slice = mask[z_proximal, :, :]
        distal_slice = mask[z_distal, :, :]
        mid_slice = mask[z_mid, :, :]

        humeral_head_center = self._find_blob_center(proximal_slice, z_proximal)
        if humeral_head_center is not None:
            landmarks.append({
                'name': 'humeral_head_center',
                'label': '肱骨头中心',
                'position': humeral_head_center.tolist(),
                'position_mm': (humeral_head_center * self.spacing + self.origin).tolist(),
                'type': 'anatomical',
                'confidence': 0.85
            })

        trochlea_center = self._find_blob_center(distal_slice, z_distal, method='split')
        if trochlea_center is not None:
            landmarks.append({
                'name': 'trochlea_center',
                'label': '滑车中心',
                'position': trochlea_center.tolist(),
                'position_mm': (trochlea_center * self.spacing + self.origin).tolist(),
                'type': 'anatomical',
                'confidence': 0.80
            })

        mid_center = self._find_blob_center(mid_slice, z_mid)
        if mid_center is not None:
            landmarks.append({
                'name': 'midshaft_center',
                'label': '骨干中点',
                'position': mid_center.tolist(),
                'position_mm': (mid_center * self.spacing + self.origin).tolist(),
                'type': 'mathematical',
                'confidence': 0.90
            })

        return landmarks

    def _detect_vertebra_landmarks(self, mask: np.ndarray) -> List[Dict[str, Any]]:
        landmarks = []

        centroid = center_of_mass(mask)
        landmarks.append({
            'name': 'vertebra_centroid',
            'label': '椎体中心',
            'position': list(centroid),
            'position_mm': (np.array(centroid) * self.spacing + self.origin).tolist(),
            'type': 'mathematical',
            'confidence': 0.95
        })

        boundary_points = self._extract_boundary_points(mask)
        if len(boundary_points) >= 12:
            try:
                hull = ConvexHull(boundary_points)
                hull_vertices = boundary_points[hull.vertices][:12]
                for i, pt in enumerate(hull_vertices):
                    landmarks.append({
                        'name': f'vertebra_surface_{i:03d}',
                        'label': f'椎体表面 {i+1}',
                        'position': pt.tolist(),
                        'position_mm': (pt * self.spacing + self.origin).tolist(),
                        'type': 'surface',
                        'confidence': 0.75
                    })
            except Exception:
                pass

        return landmarks

    def _detect_generic_landmarks(self, mask: np.ndarray) -> List[Dict[str, Any]]:
        landmarks = []

        centroid = center_of_mass(mask)
        landmarks.append({
            'name': 'centroid',
            'label': '质心',
            'position': list(centroid),
            'position_mm': (np.array(centroid) * self.spacing + self.origin).tolist(),
            'type': 'mathematical',
            'confidence': 0.95
        })

        z_max, y_max, x_max = np.where(mask)
        if len(x_max) > 0:
            extents = [
                ('superior', z_max.max(), y_max[z_max.argmax()], x_max[z_max.argmax()]),
                ('inferior', z_max.min(), y_max[z_max.argmin()], x_max[z_max.argmin()]),
                ('anterior', y_max.max(), z_max[y_max.argmax()], x_max[y_max.argmax()]),
                ('posterior', y_max.min(), z_max[y_max.argmin()], x_max[y_max.argmin()]),
                ('left', x_max.max(), z_max[x_max.argmax()], y_max[x_max.argmax()]),
                ('right', x_max.min(), z_max[x_max.argmin()], y_max[x_max.argmin()])
            ]
            labels = {
                'superior': '上端点',
                'inferior': '下端点',
                'anterior': '前端点',
                'posterior': '后端点',
                'left': '左端点',
                'right': '右端点'
            }
            for name, z, y, x in extents:
                pt = np.array([z, y, x])
                landmarks.append({
                    'name': f'extent_{name}',
                    'label': labels[name],
                    'position': pt.tolist(),
                    'position_mm': (pt * self.spacing + self.origin).tolist(),
                    'type': 'mathematical',
                    'confidence': 0.90
                })

        return landmarks

    def _find_blob_center(
        self,
        slice_data: np.ndarray,
        z_level: int,
        method: str = 'com'
    ) -> Optional[np.ndarray]:
        if slice_data.sum() == 0:
            return None

        if method == 'split':
            rows = slice_data.sum(axis=1)
            half = rows.cumsum() < rows.sum() / 2
            mid_row = np.argmax(~half)

            left_part = slice_data[:mid_row, :]
            right_part = slice_data[mid_row:, :]

            left_com = None
            right_com = None

            if left_part.sum() > 0:
                left_com = center_of_mass(left_part)
                left_com = np.array([z_level, left_com[0], left_com[1]])

            if right_part.sum() > 0:
                right_com = center_of_mass(right_part)
                right_com = np.array([z_level, mid_row + right_com[0], right_com[1]])

            if left_com is not None and right_com is not None:
                return (left_com + right_com) / 2
            elif left_com is not None:
                return left_com
            elif right_com is not None:
                return right_com

        com = center_of_mass(slice_data)
        return np.array([z_level, com[0], com[1]])

    def _extract_boundary_points(self, mask: np.ndarray) -> np.ndarray:
        dt = distance_transform_edt(mask)
        boundary = np.logical_and(dt > 0, dt <= 1)
        coords = np.array(np.where(boundary))

        if len(coords.T) > 5000:
            idx = np.random.choice(len(coords.T), 5000, replace=False)
            coords = coords[:, idx]

        return coords.T


class ProcrustesAnalyzer:
    @staticmethod
    def align(
        coordinates: np.ndarray,
        reference: Optional[np.ndarray] = None
    ) -> Tuple[np.ndarray, Dict[str, Any]]:
        coords = coordinates.astype(np.float64)
        n_points, n_dims = coords.shape

        centroid = coords.mean(axis=0)
        coords_centered = coords - centroid

        scale = np.sqrt((coords_centered ** 2).sum() / n_points)
        if scale > 0:
            coords_scaled = coords_centered / scale
        else:
            coords_scaled = coords_centered

        if reference is not None and reference.shape == coords.shape:
            ref_centered = reference - reference.mean(axis=0)
            ref_scale = np.sqrt((ref_centered ** 2).sum() / n_points)
            if ref_scale > 0:
                ref_normalized = ref_centered / ref_scale
            else:
                ref_normalized = ref_centered

            M = coords_scaled.T @ ref_normalized
            U, S, Vt = linalg.svd(M)
            R = Vt.T @ U.T

            if n_dims == 3 and np.linalg.det(R) < 0:
                Vt[-1, :] *= -1
                R = Vt.T @ U.T

            coords_rotated = coords_scaled @ R.T
        else:
            R = np.eye(n_dims)
            coords_rotated = coords_scaled

        transformation = {
            'centroid': centroid.tolist(),
            'scale': float(scale),
            'rotation_matrix': R.tolist(),
            'n_points': n_points,
            'n_dims': n_dims
        }

        return coords_rotated, transformation

    @staticmethod
    def generalized_procrustes(
        configurations: List[np.ndarray],
        max_iterations: int = 100,
        tolerance: float = 1e-6
    ) -> Tuple[List[np.ndarray], np.ndarray, Dict[str, Any]]:
        if len(configurations) == 0:
            raise ValueError("No configurations provided")

        aligned = [config.astype(np.float64) for config in configurations]

        reference = aligned[0].copy()

        for iteration in range(max_iterations):
            new_aligned = []

            for config in aligned:
                aligned_config, _ = ProcrustesAnalyzer.align(config, reference)
                new_aligned.append(aligned_config)

            mean_config = np.mean(new_aligned, axis=0)

            if reference is not None:
                change = np.sqrt(((mean_config - reference) ** 2).sum())
                if change < tolerance:
                    break

            reference = mean_config
            aligned = new_aligned

        consensus = np.mean(aligned, axis=0)

        deformations = []
        for config in aligned:
            deformation = config - consensus
            deformations.append(deformation)

        result = {
            'n_configurations': len(configurations),
            'n_iterations': iteration + 1,
            'converged': iteration < max_iterations - 1,
            'mean_deformation_norm': float(np.mean([
                np.sqrt((d ** 2).sum()) for d in deformations
            ])) if deformations else 0
        }

        return aligned, consensus, result


class TPSDeformation:
    @staticmethod
    def _radial_basis(r: float) -> float:
        if r == 0:
            return 0
        return (r ** 2) * np.log(r) if r > 0 else 0

    @staticmethod
    def compute_deformation(
        source_points: np.ndarray,
        target_points: np.ndarray,
        grid_points: np.ndarray,
        smoothing: float = 0.0
    ) -> np.ndarray:
        n = len(source_points)
        d = source_points.shape[1]

        K = np.zeros((n, n))
        for i in range(n):
            for j in range(n):
                r = np.linalg.norm(source_points[i] - source_points[j])
                K[i, j] = TPSDeformation._radial_basis(r)

        if smoothing > 0:
            K += smoothing * np.eye(n)

        P = np.column_stack([np.ones(n), source_points])

        L = np.zeros((n + d + 1, n + d + 1))
        L[:n, :n] = K
        L[:n, n:] = P
        L[n:, :n] = P.T

        rhs = np.zeros((n + d + 1, d))
        rhs[:n] = target_points

        try:
            weights = np.linalg.lstsq(L, rhs, rcond=None)[0]
        except np.linalg.LinAlgError:
            return grid_points.copy()

        w = weights[:n]
        a = weights[n:]

        m = len(grid_points)
        deformed = np.zeros_like(grid_points)

        for i in range(m):
            for dim in range(d):
                val = a[0, dim]
                for j in range(n):
                    r = np.linalg.norm(grid_points[i] - source_points[j])
                    val += w[j, dim] * TPSDeformation._radial_basis(r)
                for k in range(d):
                    val += a[k + 1, dim] * grid_points[i, k]
                deformed[i, dim] = val

        return deformed

    @staticmethod
    def generate_deformation_grid(
        source_points: np.ndarray,
        target_points: np.ndarray,
        bounds: Tuple[np.ndarray, np.ndarray],
        grid_resolution: Tuple[int, int, int] = (10, 10, 10),
        smoothing: float = 1.0
    ) -> Dict[str, Any]:
        min_bound, max_bound = bounds

        x = np.linspace(min_bound[0], max_bound[0], grid_resolution[0])
        y = np.linspace(min_bound[1], max_bound[1], grid_resolution[1])
        z = np.linspace(min_bound[2], max_bound[2], grid_resolution[2])

        X, Y, Z = np.meshgrid(x, y, z, indexing='ij')
        grid_points = np.column_stack([X.ravel(), Y.ravel(), Z.ravel()])

        deformed_points = TPSDeformation.compute_deformation(
            source_points, target_points, grid_points, smoothing
        )

        displacement = deformed_points - grid_points

        displacement_magnitude = np.sqrt((displacement ** 2).sum(axis=1))
        displacement_grid = displacement_magnitude.reshape(grid_resolution)

        deformation_field = {
            'grid_points': grid_points.tolist(),
            'deformed_points': deformed_points.tolist(),
            'displacement': displacement.tolist(),
            'displacement_magnitude': displacement_magnitude.tolist(),
            'displacement_grid': displacement_grid.tolist(),
            'grid_resolution': list(grid_resolution),
            'bounds': {
                'min': min_bound.tolist(),
                'max': max_bound.tolist()
            },
            'max_displacement': float(displacement_magnitude.max()),
            'mean_displacement': float(displacement_magnitude.mean())
        }

        return deformation_field

    @staticmethod
    def compute_bending_energy(
        source_points: np.ndarray,
        weights: np.ndarray
    ) -> float:
        n = len(source_points)
        d = source_points.shape[1]

        K = np.zeros((n, n))
        for i in range(n):
            for j in range(n):
                r = np.linalg.norm(source_points[i] - source_points[j])
                K[i, j] = TPSDeformation._radial_basis(r)

        w = weights[:n]
        energy = np.sum(w.T @ K @ w)

        return float(energy)


class GMAnalyzer:
    def __init__(self):
        self.landmarks: List[Dict[str, Any]] = []

    def set_landmarks(self, landmarks: List[Dict[str, Any]]):
        self.landmarks = landmarks

    def extract_coordinates(self) -> np.ndarray:
        if not self.landmarks:
            raise ValueError("No landmarks set")
        coords = []
        for lm in self.landmarks:
            pos = lm.get('position_mm', lm.get('position'))
            if pos:
                coords.append(pos)
        return np.array(coords)

    def analyze_shape_variation(
        self,
        configurations: List[np.ndarray]
    ) -> Dict[str, Any]:
        if len(configurations) < 2:
            raise ValueError("At least 2 configurations required for shape variation analysis")

        aligned, consensus, proc_result = ProcrustesAnalyzer.generalized_procrustes(
            configurations
        )

        all_aligned = np.vstack(aligned)
        mean_centered = all_aligned - consensus
        cov_matrix = (mean_centered.T @ mean_centered) / (len(configurations) - 1)

        eigenvalues, eigenvectors = np.linalg.eigh(cov_matrix)

        idx = np.argsort(eigenvalues)[::-1]
        eigenvalues = eigenvalues[idx]
        eigenvectors = eigenvectors[:, idx]

        total_variance = eigenvalues.sum()
        explained_variance = eigenvalues / total_variance * 100 if total_variance > 0 else np.zeros_like(eigenvalues)

        result = {
            'procrustes': proc_result,
            'consensus_shape': consensus.tolist(),
            'aligned_configurations': [a.tolist() for a in aligned],
            'pca': {
                'eigenvalues': eigenvalues.tolist(),
                'eigenvectors': eigenvectors.tolist(),
                'explained_variance': explained_variance.tolist(),
                'cumulative_variance': np.cumsum(explained_variance).tolist(),
                'n_components': len(eigenvalues)
            },
            'n_landmarks': consensus.shape[0],
            'n_dimensions': consensus.shape[1]
        }

        return result

    def compute_tps_deformation(
        self,
        source_coords: np.ndarray,
        target_coords: np.ndarray,
        bounds: Optional[Tuple[np.ndarray, np.ndarray]] = None,
        grid_resolution: Tuple[int, int, int] = (8, 8, 8),
        smoothing: float = 1.0
    ) -> Dict[str, Any]:
        if bounds is None:
            all_points = np.vstack([source_coords, target_coords])
            min_bound = all_points.min(axis=0) - 10
            max_bound = all_points.max(axis=0) + 10
            bounds = (min_bound, max_bound)

        deformation = TPSDeformation.generate_deformation_grid(
            source_coords, target_coords, bounds, grid_resolution, smoothing
        )

        return deformation

    def compute_centroid_size(self, coordinates: np.ndarray) -> float:
        centroid = coordinates.mean(axis=0)
        diff = coordinates - centroid
        size = np.sqrt((diff ** 2).sum())
        return float(size)

    def compute_interlandmark_distances(
        self,
        coordinates: np.ndarray
    ) -> Dict[str, Any]:
        n = len(coordinates)
        distances = []
        pairs = []

        for i in range(n):
            for j in range(i + 1, n):
                dist = np.linalg.norm(coordinates[i] - coordinates[j])
                distances.append(float(dist))
                pairs.append({'i': i, 'j': j, 'distance': float(dist)})

        return {
            'distances': distances,
            'pairs': pairs,
            'mean_distance': float(np.mean(distances)) if distances else 0,
            'max_distance': float(np.max(distances)) if distances else 0,
            'min_distance': float(np.min(distances)) if distances else 0,
            'n_pairs': len(pairs)
        }
