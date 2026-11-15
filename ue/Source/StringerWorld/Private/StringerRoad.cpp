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
			H += -30.0 * In * In + 9.0 * FMath::Exp(-FMath::Square((T - 1.08) / 0.24));     // the dish, then the lip thrown up round it
		}
	}
	return H;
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
		Verts.Reserve((Nx + 1) * (Ny + 1));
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
				if (bTaken)
				{
					continue;
				}
				const int32 A = y * (Nx + 1) + x, B = A + 1, C = A + Nx + 1, D = C + 1;
				// Both windings: whichever the renderer keeps, the surface is there, lit by the same normals.
				Tris.Append({ A, C, B, B, C, D, A, B, C, B, D, C });
			}
		}
		Mesh->CreateMeshSection_LinearColor(i, Verts, Tris, Normals, Uv, TArray<FLinearColor>(), TArray<FProcMeshTangent>(), false);
		if (Surface)
		{
			Mesh->SetMaterial(i, Surface);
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
