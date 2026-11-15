#include "StringerRoad.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

AStringerRoad::AStringerRoad()
{
	PrimaryActorTick.bCanEverTick = false;
	Mesh = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Mesh"));
	RootComponent = Mesh;
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);    // nothing in the game is moved by physics
}

double AStringerRoad::BankAt(double X, double Y) const
{
	double H = 0.0;
	for (const FVector4& B : Banks)
	{
		if (X < B.X || X > B.Z || Y < B.Y || Y > B.W)
		{
			continue;
		}
		const bool bAlongX = (B.Z - B.X) >= (B.W - B.Y);
		const double Half = 0.5 * (bAlongX ? B.W - B.Y : B.Z - B.X);
		const double Across = (bAlongX ? Y - 0.5 * (B.Y + B.W) : X - 0.5 * (B.X + B.Z)) / Half;
		const double Along = bAlongX ? X : Y;
		const double FromEnd = bAlongX ? FMath::Min(X - B.X, B.Z - X) : FMath::Min(Y - B.Y, B.W - Y);
		// A ridge that falls to nothing at its edges and its two ends, heaped unevenly along its length and lumpy all over.
		const double Ridge = FMath::Square(FMath::Max(0.0, 1.0 - Across * Across)) * FMath::Clamp(FromEnd / 220.0, 0.0, 1.0);
		const double Heap = 0.72 + 0.2 * FMath::Sin(Along / 170.0 + 1.0) + 0.08 * FMath::Sin(Along / 47.0);
		H = FMath::Max(H, Ridge * (BankCm * Heap + 5.0 * FMath::Sin(X / 21.0 + Y / 9.0) * FMath::Sin(Y / 17.0 - X / 13.0)));
	}
	return H;
}

double AStringerRoad::HeightAt(double X, double Y) const
{
	double Flat = 1.0;      // 1 at a gutter, 0 on a crown; a crossing multiplies its two streets so it stays high to its corners
	double Crown = 0.0;
	bool bOn = false;
	for (const FVector4& R : Rects)
	{
		if (X < R.X || X > R.Z || Y < R.Y || Y > R.W)
		{
			continue;
		}
		const bool bAlongX = (R.Z - R.X) >= (R.W - R.Y);
		const double Half = 0.5 * (bAlongX ? R.W - R.Y : R.Z - R.X);
		const double Across = bAlongX ? Y - 0.5 * (R.Y + R.W) : X - 0.5 * (R.X + R.Z);
		const double FromEnd = bAlongX ? FMath::Min(X - R.X, R.Z - X) : FMath::Min(Y - R.Y, R.W - Y);
		const double U = FMath::Clamp(FMath::Abs(Across) / Half, 0.0, 1.0);
		// A street that ends against another's gutter loses its crown over its last four metres, so there is no lip.
		Flat *= 1.0 - (1.0 - U * U) * FMath::Clamp(FromEnd / 400.0, 0.0, 1.0);
		Crown = FMath::Max(Crown, Half * CrownPerCm);
		bOn = true;
	}
	if (!bOn)
	{
		return 0.0;
	}
	double H = Crown * (1.0 - Flat);
	H += RoughCm * (1.2 * FMath::Sin(X / 310.0 + 1.3) * FMath::Sin(Y / 270.0 + 0.4) + 0.8 * FMath::Sin(X / 97.0 + Y / 131.0)
		+ 0.5 * FMath::Sin(X / 53.0 - Y / 61.0 + 2.0));
	for (const FVector& C : Craters)
	{
		const double T = FMath::Sqrt(FMath::Square(X - C.X) + FMath::Square(Y - C.Y)) / FMath::Max(C.Z, 1.0);
		if (T < 2.0)
		{
			const double In = FMath::Max(0.0, 1.0 - T * T);
			H += -40.0 * In * In + 9.0 * FMath::Exp(-FMath::Square((T - 1.08) / 0.24));     // the pit, then the lip thrown up round it
			H += 2.5 * In * FMath::Sin(X / 9.0) * FMath::Sin(Y / 11.0);                     // its floor is churned
		}
	}
	return H + BankAt(X, Y);
}

void AStringerRoad::Rebuild()
{
	Mesh->ClearAllMeshSections();
	for (int32 i = 0; i < Rects.Num(); ++i)
	{
		const FVector4& R = Rects[i];
		const bool bAlongX = (R.Z - R.X) >= (R.W - R.Y);
		// A metre along the street and half a metre across it: the crown is the shape that needs the points.
		const int32 Nx = FMath::Max(1, FMath::CeilToInt32((R.Z - R.X) / (bAlongX ? 100.0 : 50.0)));
		const int32 Ny = FMath::Max(1, FMath::CeilToInt32((R.W - R.Y) / (bAlongX ? 50.0 : 100.0)));
		TArray<FVector> Verts;
		TArray<FVector> Normals;
		TArray<FVector2D> Uv;
		TArray<int32> Tris;
		TArray<int32> EarthTris;
		Verts.Reserve((Nx + 1) * (Ny + 1));
		// Round each crater the street's own grid is left out and a much finer one put in, cell edge to cell edge.
		struct FPatch { int32 X0, X1, Y0, Y1; FVector Crater; };      // Crater.Z of 0 marks a bank
		TArray<FPatch> Patches;
		for (const FVector& C : Craters)
		{
			bool bMine = C.X > R.X && C.X < R.Z && C.Y > R.Y && C.Y < R.W;
			for (int32 j = 0; j < i && bMine; ++j)
			{
				bMine = !(C.X > Rects[j].X && C.X < Rects[j].Z && C.Y > Rects[j].Y && C.Y < Rects[j].W);
			}
			if (bMine)
			{
				const double Reach = 2.2 * C.Z;
				Patches.Add({ FMath::Clamp(FMath::FloorToInt32((C.X - Reach - R.X) / (R.Z - R.X) * Nx), 0, Nx),
					FMath::Clamp(FMath::CeilToInt32((C.X + Reach - R.X) / (R.Z - R.X) * Nx), 0, Nx),
					FMath::Clamp(FMath::FloorToInt32((C.Y - Reach - R.Y) / (R.W - R.Y) * Ny), 0, Ny),
					FMath::Clamp(FMath::CeilToInt32((C.Y + Reach - R.Y) / (R.W - R.Y) * Ny), 0, Ny), C });
			}
		}
		for (const FVector4& B : Banks)
		{
			const double Mx = 0.5 * (B.X + B.Z), My = 0.5 * (B.Y + B.W);
			bool bMine = Mx > R.X && Mx < R.Z && My > R.Y && My < R.W;
			for (int32 j = 0; j < i && bMine; ++j)
			{
				bMine = !(Mx > Rects[j].X && Mx < Rects[j].Z && My > Rects[j].Y && My < Rects[j].W);
			}
			if (bMine)
			{
				Patches.Add({ FMath::Clamp(FMath::FloorToInt32((B.X - R.X) / (R.Z - R.X) * Nx), 0, Nx),
					FMath::Clamp(FMath::CeilToInt32((B.Z - R.X) / (R.Z - R.X) * Nx), 0, Nx),
					FMath::Clamp(FMath::FloorToInt32((B.Y - R.Y) / (R.W - R.Y) * Ny), 0, Ny),
					FMath::Clamp(FMath::CeilToInt32((B.W - R.Y) / (R.W - R.Y) * Ny), 0, Ny), FVector(Mx, My, 0.0) });
			}
		}
		for (int32 y = 0; y <= Ny; ++y)
		{
			for (int32 x = 0; x <= Nx; ++x)
			{
				const double Px = R.X + (R.Z - R.X) * x / Nx;
				const double Py = R.Y + (R.W - R.Y) * y / Ny;
				Verts.Add(FVector(Px, Py, BaseZ + HeightAt(Px, Py)));
				// Slope by differences, taken inside the street so its edge isn't read as a cliff.
				const double Ex = Px + 10.0 > R.Z ? -10.0 : 10.0;
				const double Ey = Py + 10.0 > R.W ? -10.0 : 10.0;
				const double H0 = HeightAt(Px, Py);
				Normals.Add(FVector(-(HeightAt(Px + Ex, Py) - H0) / Ex, -(HeightAt(Px, Py + Ey) - H0) / Ey, 1.0).GetSafeNormal());
				Uv.Add(FVector2D(Px / 400.0, Py / 400.0));
			}
		}
		for (int32 y = 0; y < Ny; ++y)
		{
			for (int32 x = 0; x < Nx; ++x)
			{
				const double Cx = R.X + (R.Z - R.X) * (x + 0.5) / Nx;
				const double Cy = R.Y + (R.W - R.Y) * (y + 0.5) / Ny;
				bool bTaken = false;        // a crossing belongs to the first street that covers it
				for (int32 j = 0; j < i && !bTaken; ++j)
				{
					bTaken = Cx > Rects[j].X && Cx < Rects[j].Z && Cy > Rects[j].Y && Cy < Rects[j].W;
				}
				for (const FPatch& P : Patches)
				{
					bTaken = bTaken || (x >= P.X0 && x < P.X1 && y >= P.Y0 && y < P.Y1);
				}
				if (bTaken)
				{
					continue;
				}
				const int32 A = y * (Nx + 1) + x, B = A + 1, C = A + Nx + 1, D = C + 1;
				// Both windings: whichever the renderer keeps, the surface is there, lit by the same normals.
				Tris.Append({ A, C, B, B, C, D, A, B, C, B, D, C });
			}
		}
		for (const FPatch& P : Patches)
		{
			const double Ax = R.X + (R.Z - R.X) * P.X0 / Nx, Bx = R.X + (R.Z - R.X) * P.X1 / Nx;
			const double Ay = R.Y + (R.W - R.Y) * P.Y0 / Ny, By = R.Y + (R.W - R.Y) * P.Y1 / Ny;
			const int32 Fx = FMath::Max(1, FMath::CeilToInt32((Bx - Ax) / 12.5)), Fy = FMath::Max(1, FMath::CeilToInt32((By - Ay) / 12.5));
			const int32 Base = Verts.Num();
			for (int32 y = 0; y <= Fy; ++y)
			{
				for (int32 x = 0; x <= Fx; ++x)
				{
					const double Px = Ax + (Bx - Ax) * x / Fx, Py = Ay + (By - Ay) * y / Fy;
					const double H0 = HeightAt(Px, Py);
					Verts.Add(FVector(Px, Py, BaseZ + H0));
					Normals.Add(FVector(-(HeightAt(Px + 5.0, Py) - H0) / 5.0, -(HeightAt(Px, Py + 5.0) - H0) / 5.0, 1.0).GetSafeNormal());
					Uv.Add(FVector2D(Px / 400.0, Py / 400.0));
				}
			}
			for (int32 y = 0; y < Fy; ++y)
			{
				for (int32 x = 0; x < Fx; ++x)
				{
					const double Cx = Ax + (Bx - Ax) * (x + 0.5) / Fx, Cy = Ay + (By - Ay) * (y + 0.5) / Fy;
					// The road is gone inside the lip, raggedly: what shows there is earth.
					const double T = FMath::Sqrt(FMath::Square(Cx - P.Crater.X) + FMath::Square(Cy - P.Crater.Y)) / FMath::Max(P.Crater.Z, 1.0);
					const double Edge = 0.98 + 0.07 * FMath::Sin(FMath::Atan2(Cy - P.Crater.Y, Cx - P.Crater.X) * 7.0) + 0.04 * FMath::Sin(Cx / 6.0 + Cy / 5.0);
					const bool bEarth = P.Crater.Z > 0.0 ? T < Edge : BankAt(Cx, Cy) > 3.0 + 2.0 * FMath::Sin(Cx / 14.0 + Cy / 11.0);
					const int32 A = Base + y * (Fx + 1) + x, B = A + 1, C = A + Fx + 1, D = C + 1;
					(bEarth ? EarthTris : Tris).Append({ A, C, B, B, C, D, A, B, C, B, D, C });
				}
			}
		}
		Mesh->CreateMeshSection_LinearColor(2 * i, Verts, Tris, Normals, Uv, TArray<FLinearColor>(), TArray<FProcMeshTangent>(), false);
		if (Surface)
		{
			Mesh->SetMaterial(2 * i, Surface);
		}
		if (EarthTris.Num() > 0)
		{
			Mesh->CreateMeshSection_LinearColor(2 * i + 1, Verts, EarthTris, Normals, Uv, TArray<FLinearColor>(), TArray<FProcMeshTangent>(), false);
			if (Earth)
			{
				Mesh->SetMaterial(2 * i + 1, Earth);
			}
		}
	}
}

void AStringerRoad::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	Rebuild();
}

void AStringerRoad::BeginPlay()
{
	Super::BeginPlay();
	Rebuild();
}
